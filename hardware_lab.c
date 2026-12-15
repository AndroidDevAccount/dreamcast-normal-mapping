/* Real-console isolation harness. The menu uses a CPU bitmap blitter and no
 * PVR tile lists. The unfinished game revision is deliberately not launched. */
#include <kos.h>
#include <dc/asic.h>
static int lab_submit(const void *,size_t);
#define pvr_prim lab_submit
#define main sector9_unreleased_game_main
#include "main.c"
#undef main
#undef pvr_prim

#define LAB_VERTEX_LIMIT (2*1024*1024)
#define LAB_OPB_RESERVE 3
#define LAB_TEST_COUNT 18
typedef struct {
    uint32_t magic,frame,in_menu,test,model,lod,passes,submission,reader,projection;
    uint32_t opb_errors,isp_errors,ta_errors,strip_errors,file_checks,file_failures,ram_errors,budget_refusals;
    uint32_t gpu_bytes,gpu_max_bytes,gpu_limit,opb_reserve,triangles,rendered_frames,captures;
    uint32_t model_payload_crc,expected_crc,vram_free,load_count,tests_completed,completed_mask,fatal_error,fps100;
} LabStats;
volatile LabStats lab_stats;
static int lab_menu=1,lab_choice,lab_test,lab_submission=0,lab_projection,lab_gpu,lab_loading;
static volatile int lab_fault; /* First PVR interrupt this test, indexed from 1. */
static volatile uint32_t lab_fault_code,lab_fault_mask,lab_fault_opb_pos,lab_fault_vtx_pos;
static volatile int lab_fault_age;
static uint32_t lab_param_errors;
static uint64_t lab_ta_wait_us;
enum { LAB_EXIT_CLOSED, LAB_EXIT_WAIT_RELEASE, LAB_EXIT_READY };
static int lab_exit_prompt;
static int lab_menu_alert;
static char lab_menu_status[72],lab_menu_detail[72];
static int lab_model=2,lab_lod,lab_spin,lab_age,lab_budget,lab_checking,lab_check_index,menu_dirty=1;
static float lab_light_angle=-.7f;
static int lab_mask_only;
static uint32_t lab_buttons,lab_frames,lab_fps_frames;static uint64_t lab_fps_time,lab_previous;
static pvr_dr_state_t lab_dr_state;
static uint32_t lab_vertex_limit=LAB_VERTEX_LIMIT,cpu_page;
static int lab_left_trigger,lab_right_trigger;
static uint16_t cpu_font[256*256];
static MeshSlot lab_room;static char lab_message[100];
static const char *lab_names[]={
    "CPU MENU / DISC FILE CHECKS","SOLID TRIANGLES / DEPTH","RGB565 UV CHECKER","NATIVE BUMP TEXTURE ONLY",
    "BUMP + COLOUR: TWO PASSES","MODEL: REFERENCE GOURAUD","MODEL: NATIVE BUMP TWO PASSES","MODEL: GLOSS THREE PASSES",
    "MODEL LOADING / RAM CHECKS","SUBMISSION / MATRIX COMPARISON","TILE-LIST STRESS + ERROR COUNTERS","CASTLE: DIRECT ROOM PREVIEW","FONT / ALPHA-CUTOUT MATERIAL",
    "FULL: ROBOT FACE / HELMET","FULL: ORIGINAL ROBOT CORRIDOR","FULL: WALKABLE MODEL MUSEUM","FULL: ZOMBIE CORRIDOR","FULL: CASTLE + GREEN KEEPER"
};
static const uint16_t lab_events[]={ASIC_EVT_PVR_OPB_OUTOFMEM,ASIC_EVT_PVR_ISP_OUTOFMEM,ASIC_EVT_PVR_TA_INPUT_ERR,ASIC_EVT_PVR_TA_INPUT_OVERFLOW,ASIC_EVT_PVR_STRIP_HALT,ASIC_EVT_PVR_PARAM_OUTOFMEM};
static const char *const lab_event_names[]={"OPB OUT OF MEMORY","ISP OUT OF MEMORY","TA INPUT ERROR","TA INPUT OVERFLOW","STRIP HALT","PARAM OUT OF MEMORY"};
static asic_evt_handler_entry_t lab_old_handlers[6];
/* KOS's pvr_sync_reg_buffer() writes PVR_TA_OPB_END before PVR_TA_INIT_GO.
 * When flipping from buffer 1 (0x6xxxxx) back to buffer 0 (0x2xxxxx), real
 * PowerVR2 silicon briefly compares old TA_NEXT_OPB >= new TA_OL_LIMIT and
 * latches SB_ISTERR bit 3 (OPB_OUTOFMEM) before TA_INIT_GO reloads TA_NEXT_OPB.
 * Clear only a latch introduced during that register swap; keep genuine faults. */
extern void __real_pvr_sync_reg_buffer(void);
void __wrap_pvr_sync_reg_buffer(void){
    int irq=irq_disable();
    uint32_t opb_bit=1u<<(ASIC_EVT_PVR_OPB_OUTOFMEM&0xff);
    uint32_t was_set=(*(volatile uint32_t*)ASIC_ACK_C)&opb_bit;
    __real_pvr_sync_reg_buffer();
    if(!was_set){*(volatile uint32_t*)ASIC_ACK_C=opb_bit;(void)(*(volatile uint32_t*)ASIC_ACK_C);}
    irq_restore(irq);
}
typedef struct {char path[104];uint32_t bytes,whole,payload;} FileCheck;
static FileCheck lab_files[512];static int lab_file_count;
static uint32_t fnv(const void *data,size_t bytes){const uint8_t *p=data;uint32_t h=2166136261u;while(bytes--)h=(h^*p++)*16777619u;return h;}
static void verify_asset(const char *path,const void *data,size_t bytes){
    for(int i=0;i<lab_file_count;i++)if(!strcmp(path,lab_files[i].path)){
        lab_stats.file_checks++;if(bytes!=lab_files[i].bytes||fnv(data,bytes)!=lab_files[i].whole){lab_stats.file_failures++;snprintf(lab_message,sizeof(lab_message),"FILE CHECK FAILED: %s",path);}return;
    }
}
static void check_mesh_ram(void){
    if(!mesh.v)return;uint32_t hash=fnv(mesh.v,mesh.bytes-16);lab_stats.model_payload_crc=hash;
    if(lab_stats.expected_crc&&hash!=lab_stats.expected_crc)lab_stats.ram_errors++;
    for(int i=0;i<64;i++)if(((uint8_t*)mesh.v)[mesh.bytes+i]!=0xa7){lab_stats.ram_errors++;break;}
}
static void gpu_error(uint32_t code,void *data){int index=(int)(uintptr_t)data;
    if(!lab_fault){lab_fault=index+1;lab_fault_code=code;lab_fault_age=lab_age;lab_fault_opb_pos=PVR_GET(PVR_TA_OPB_POS)<<2;lab_fault_vtx_pos=PVR_GET(PVR_TA_VERTBUF_POS);}
    lab_fault_mask|=1u<<index;
    if(index==0)lab_stats.opb_errors++;else if(index==1)lab_stats.isp_errors++;else if(index==4)lab_stats.strip_errors++;else if(index==5){lab_param_errors++;lab_stats.opb_errors++;}else lab_stats.ta_errors++;
    if(lab_old_handlers[index].hdl)lab_old_handlers[index].hdl(code,lab_old_handlers[index].data);
}
static int lab_submit(const void *data,size_t bytes){
    if(((uintptr_t)data&7)||(bytes&31)){lab_stats.fatal_error++;return -1;}
    if(lab_submission==1)return pvr_prim(data,bytes);
    for(size_t offset=0;offset<bytes;offset+=32){const uint32_t *p=(const uint32_t*)((const uint8_t*)data+offset);
        if(lab_submission==2){volatile uint32_t *target=(volatile uint32_t*)pvr_dr_target(lab_dr_state);for(int j=0;j<8;j++)target[j]=p[j];pvr_dr_commit((void*)target);}
        else if(pvr_prim(p,32))return -1;}return 0;
}
static unsigned spread(unsigned x){x=(x|(x<<8))&0x00ff00ff;x=(x|(x<<4))&0x0f0f0f0f;x=(x|(x<<2))&0x33333333;return(x|(x<<1))&0x55555555;}
static void software_text(int x,int y,const char *text,uint16_t colour){
    for(;*text;text++,x+=11){unsigned c=(unsigned char)*text;if(c<32||c>127)continue;int index=c-32,sx=(index%16)*16,sy=(index/16)*24;
        for(int j=0;j<20&&y+j<480;j++)for(int i=0;i<12&&x+i<640;i++)if(cpu_font[(sy+j)*256+sx+i]&0x8000)vram_s[(y+j)*640+x+i]=colour;
    }
}
static void software_rect(int x,int y,int w,int h,uint16_t colour){
    for(int j=0;j<h&&y+j<480;j++)if(y+j>=0)for(int i=0;i<w&&x+i<640;i++)if(x+i>=0)vram_s[(y+j)*640+x+i]=colour;
}
static void draw_software_menu(void){
    cpu_page^=640*480*2;vid_set_vram(cpu_page);
    vid_clear(6,11,17);software_text(22,26,"SECTOR 9 / HARDWARE LAB R5 / EXIT CONFIRM",0x9f7b);
    uint16_t box_bg=lab_menu_alert?0x9021:0x10a4,box_border=lab_menu_alert?0xffe0:0x4390;
    software_rect(16,48,608,48,box_border);software_rect(18,50,604,44,box_bg);
    char heading[80],detail[80];
    if(lab_checking){
        snprintf(heading,sizeof(heading),"CHECKING DISC: %d / %d - START CANCELS",lab_check_index,lab_file_count);
        snprintf(detail,sizeof(detail),"VERIFYING PACKAGED ASSET CHECKSUMS...");
    }else if(lab_menu_alert){
        snprintf(heading,sizeof(heading),"%s",lab_menu_status);
        snprintf(detail,sizeof(detail),"%s",lab_menu_detail);
    }else{
        snprintf(heading,sizeof(heading),"%s",lab_menu_status[0]?lab_menu_status:"SELECT A TEST WITH THE D-PAD, THEN PRESS A.");
        snprintf(detail,sizeof(detail),"%s",lab_menu_detail[0]?lab_menu_detail:"START IN ANY 3D TEST OPENS AN EXIT PROMPT.");
    }
    software_text(24,52,heading,lab_menu_alert?0xffe0:0xffff);
    software_text(24,74,detail,lab_menu_alert?0xffff:0x9f7b);
    int first=lab_choice>10?lab_choice-10:0;for(int row=0;row<11&&first+row<LAB_TEST_COUNT;row++){int i=first+row;char line[70];snprintf(line,sizeof(line),"%c %02d %s",lab_choice==i?'>':' ',i,lab_names[i]);software_text(22,102+row*22,line,lab_choice==i?0xffff:0x8cb3);}
    software_text(22,350,first?"SCROLL UP FOR ISOLATION TESTS 00-12":"SCROLL DOWN FOR FULL SCENE TESTS 13-17",0x8cb3);
    char status[100];int any_gpu=(lab_stats.opb_errors|lab_stats.isp_errors|lab_stats.ta_errors|lab_stats.strip_errors|lab_param_errors)!=0;
    snprintf(status,sizeof(status),"GPU ERR OPB:%lu ISP:%lu TA:%lu STRIP:%lu PRM:%lu",(unsigned long)lab_stats.opb_errors,(unsigned long)lab_stats.isp_errors,(unsigned long)lab_stats.ta_errors,(unsigned long)lab_stats.strip_errors,(unsigned long)lab_param_errors);software_text(22,376,status,any_gpu?0xf9a6:0xfdcf);
    int any_sys=(lab_stats.file_failures|lab_stats.ram_errors|lab_stats.fatal_error)!=0;
    snprintf(status,sizeof(status),"CD:%lu FAIL:%lu RAM:%lu FATAL:%lu BTN:%04lX",(unsigned long)lab_stats.file_checks,(unsigned long)lab_stats.file_failures,(unsigned long)lab_stats.ram_errors,(unsigned long)lab_stats.fatal_error,(unsigned long)(lab_buttons&0xffff));software_text(22,400,status,any_sys?0xf9a6:0xbdf7);
    software_text(22,426,"D-PAD SELECT / A RUN / START OPENS EXIT PROMPT",0xbdf7);
    vid_waitvbl();vid_set_start(cpu_page);
}
static void init_headers(void){
    pvr_poly_cxt_t c;pvr_poly_cxt_col(&c,PVR_LIST_TR_POLY);c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_ALWAYS;c.depth.write=PVR_DEPTHWRITE_DISABLE;pvr_poly_compile(&ui_hdr,&c);
    pvr_poly_cxt_col(&c,PVR_LIST_TR_POLY);c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.depth.write=PVR_DEPTHWRITE_DISABLE;pvr_poly_compile(&flat,&c);
    fontmem=load_txr("/cd/font.rgb",256*256*2);pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_ARGB1555|PVR_TXRFMT_TWIDDLED,256,256,fontmem,PVR_FILTER_NONE);c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_ALWAYS;c.depth.write=PVR_DEPTHWRITE_DISABLE;c.txr.env=PVR_TXRENV_MODULATEALPHA;pvr_poly_compile(&font_hdr,&c);
    uint16_t colour[64*64] __attribute__((aligned(32))),bump[64*64] __attribute__((aligned(32)));
    for(int y=0;y<64;y++)for(int x=0;x<64;x++){unsigned at=spread(y)|(spread(x)<<1);colour[at]=((x/8+y/8)&1)?0xc618:0x19ff;float nx=sinf(x*.38f)*.43f,ny=cosf(y*.38f)*.43f,nz=1/sqrtf(1+nx*nx+ny*ny);int s=asinf(nz)*255/(PI*.5f),r=(int)((atan2f(ny,nx)+PI)*255/(2*PI));bump[at]=(s<<8)|(r&255);}
    tex[0].size=64;tex[0].c=pvr_mem_malloc(sizeof(colour));tex[0].n=pvr_mem_malloc(sizeof(bump));if(!tex[0].c||!tex[0].n){lab_stats.fatal_error++;return;}pvr_txr_load(colour,tex[0].c,sizeof(colour));pvr_txr_load(bump,tex[0].n,sizeof(bump));make_headers(&tex[0],0);
}
static void lab_load_subject(void){
    check_mesh_ram();lab_loading=1;model_id=lab_model;lod=lab_lod;encounter_on=0;load_model();lab_stats.load_count++;lab_loading=0;
    lab_stats.expected_crc=0;char path[104];snprintf(path,sizeof(path),"/cd/%s/l%d.bin",catalog[model_id].dir,lod);
    for(int i=0;i<lab_file_count;i++)if(!strcmp(path,lab_files[i].path))lab_stats.expected_crc=lab_files[i].payload;
    check_mesh_ram();lab_stats.model=model_id;lab_stats.lod=lod;
    if(error_text[0])lab_stats.fatal_error++;
}
static void lab_cycle_pass(void);
#include "lab_museum.h"
static void lab_room_textures(void){
    free_material(0);tex[0].size=256;tex[0].c=load_txr("/cd/wall.rgb",256*256*2);tex[0].n=load_txr("/cd/wall.sr",256*256*2);tex[0].s=load_txr("/cd/metal.env",128*128*2);make_headers(&tex[0],128);
    glowmem=load_txr("/cd/glow.argb",64*64*2);pvr_poly_cxt_t c;pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_ARGB4444|PVR_TXRFMT_TWIDDLED,64,64,glowmem,PVR_FILTER_BILINEAR);c.gen.culling=PVR_CULLING_NONE;c.depth.write=PVR_DEPTHWRITE_DISABLE;c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.blend.src=PVR_BLEND_SRCALPHA;c.blend.dst=PVR_BLEND_ONE;pvr_poly_compile(&glow_hdr,&c);
}
static void lab_full_scene(int test){
    lab_projection=1;static_environment_ready=0;bump_on=extra_on=0;room_length=28;room_height=4.8f;pause_mode=0;encounter_freeze=0;
    if(test<16){lab_model=test==13?5:test==14?0:2;lab_lod=0;lab_load_subject();
        if(test==13){bump_on=1;zoom=3.8f;inspect_height=2.7f;}
        else{lab_room_textures();walk_mode=test==14;camera=vec(0,1.7f,5.5f);yaw=pitch=0;if(test==15){museum_initialize();museum_update();}}
    }else{
        lab_room_textures();game_state.initialized=0;
        if(test==16){room_id=0;encounter_start(1);load_weapon();load_torch();for(int i=0;i<4;i++)fixtures[i].p=vec(i&1?1.6f:-1.6f,room_height-.38f,1+i*6);}
        else{world_load(2,0);camera=vec(-1.5f,1.7f,16);yaw=pitch=0;game_state.saved_camera=camera;game_state.saved_yaw=game_state.saved_pitch=0;}
        lab_model=model_id;lab_lod=lod;lab_stats.expected_crc=0;
        for(int i=0;i<lab_file_count;i++)if(!strcmp(lab_files[i].path,"/cd/encounter/zombie.bin"))lab_stats.expected_crc=lab_files[i].payload;
        lab_stats.model=model_id;lab_stats.lod=lod;lab_stats.load_count++;check_mesh_ram();
    }
    if(error_text[0])lab_stats.fatal_error++;
}
static void stop_gpu(void){
    if(!lab_gpu)return;check_mesh_ram();for(int i=0;i<6;i++){asic_evt_disable(lab_events[i],ASIC_IRQ_DEFAULT);asic_evt_set_handler(lab_events[i],lab_old_handlers[i].hdl,lab_old_handlers[i].data);}
    /* pvr_shutdown resets the hardware without waiting for a damaged frame. */
    pvr_shutdown();lab_gpu=0;free(mesh.v);free(mesh_world);free(mesh_cv);free(mesh_lit);free(mesh_pv);free(mesh_tangent);free(mesh_position_ref);memset(&mesh,0,sizeof(mesh));mesh_world=NULL;mesh_cv=NULL;mesh_lit=NULL;mesh_pv=NULL;mesh_tangent=NULL;mesh_position_ref=NULL;
    museum_release();room_clip_release();procedural_walk=model_force_gouraud=0;destroy_mesh_slot(&lab_room);destroy_mesh_slot(&room_mesh);destroy_mesh_slot(&weapon_mesh);destroy_mesh_slot(&torch_mesh);for(int i=0;i<3;i++)destroy_mesh_slot(&npc_mesh[i]);npc_count=0;
    free(animation_data);animation_data=NULL;animation_poses=NULL;animation_active=0;free(hit_vertices);hit_vertices=NULL;hit_capacity=0;encounter_on=0;game_state.initialized=0;memset(enemy_room_ready,0,sizeof(enemy_room_ready));memset(light_room_ready,0,sizeof(light_room_ready));
    memset(tex,0,sizeof(tex));memset(material_reflection,0,sizeof(material_reflection));fontmem=glowmem=NULL;lab_stats.expected_crc=0;vid_set_mode(DM_640x480,PM_RGB565);lab_menu=1;lab_stats.in_menu=1;menu_dirty=1;
}
static void return_to_test_list(const char *reason,int is_error){
    int fault=lab_fault;
    uint32_t fcode=lab_fault_code,fmask=lab_fault_mask;
    uint32_t opb_pos=lab_fault_opb_pos,vtx_pos=lab_fault_vtx_pos;
    int frames=fault?lab_fault_age:lab_age;
    if(lab_gpu&&!fault){opb_pos=PVR_GET(PVR_TA_OPB_POS)<<2;vtx_pos=PVR_GET(PVR_TA_VERTBUF_POS);}
    char err_copy[96];snprintf(err_copy,sizeof(err_copy),"%s",error_text);
    stop_gpu();
    if(fault){reason=lab_event_names[fault-1];is_error=1;}
    if(!reason)reason="UNKNOWN ABORT";
    lab_menu_alert=is_error?1:0;
    if(is_error){
        snprintf(lab_menu_status,sizeof(lab_menu_status),"! ABORT TEST %02d: %s (F:%d)",lab_test,reason,frames);
        if(fault)snprintf(lab_menu_detail,sizeof(lab_menu_detail),"IRQ:%04lX M:%02lX OPB:%06lX VTX:%06lX",(unsigned long)fcode,(unsigned long)fmask,(unsigned long)(opb_pos&0xffffff),(unsigned long)(vtx_pos&0xffffff));
        else if(err_copy[0])snprintf(lab_menu_detail,sizeof(lab_menu_detail),"ERR: %.46s",err_copy);
        else snprintf(lab_menu_detail,sizeof(lab_menu_detail),"FRAMES:%d FATAL:%lu OPB:%06lX VTX:%06lX",frames,(unsigned long)lab_stats.fatal_error,(unsigned long)(opb_pos&0xffffff),(unsigned long)(vtx_pos&0xffffff));
    }else{
        snprintf(lab_menu_status,sizeof(lab_menu_status),"TEST %02d / %s (%d FRAMES)",lab_test,reason,frames);
        if(err_copy[0])snprintf(lab_menu_detail,sizeof(lab_menu_detail),"NOTE: %.45s",err_copy);
        else snprintf(lab_menu_detail,sizeof(lab_menu_detail),"SELECT A TEST WITH THE D-PAD, THEN PRESS A.");
    }
    lab_exit_prompt=LAB_EXIT_CLOSED;lab_ta_wait_us=0;
    lab_menu=1;lab_stats.in_menu=1;menu_dirty=1;
}
static void start_test(int test){
    lab_test=test;lab_age=0;lab_fault=0;lab_fault_code=0;lab_fault_mask=0;lab_fault_age=0;lab_fault_opb_pos=0;lab_fault_vtx_pos=0;lab_ta_wait_us=0;
    lab_stats.test=test;lab_menu=0;lab_stats.in_menu=0;lab_message[0]=error_text[0]=0;
    lab_exit_prompt=LAB_EXIT_CLOSED;lab_menu_alert=0;lab_menu_status[0]=0;lab_menu_detail[0]=0;
    lab_mask_only=0;
    if(!test){lab_checking=1;lab_check_index=0;lab_menu=1;lab_stats.in_menu=1;menu_dirty=1;return;}
    prefer_high_normals=test>=5&&test<=9&&lab_model==4;
    lab_vertex_limit=test>=14||prefer_high_normals?1536*1024:LAB_VERTEX_LIMIT;
    if(test>=14)lab_submission=1;
    pvr_init_params_t params={.opb_sizes={PVR_BINSIZE_32,0,PVR_BINSIZE_32,0,PVR_BINSIZE_16},.vertex_buf_size=lab_vertex_limit,.autosort_disabled=1,.opb_overflow_count=LAB_OPB_RESERVE};
    if(pvr_init(&params)){lab_stats.fatal_error++;return_to_test_list("PVR INIT FAILED",1);return;}lab_gpu=1;pvr_set_bg_color(.025f,.035f,.05f);
    *(volatile uint32_t*)ASIC_ACK_C=0x3fu;
    for(int i=0;i<6;i++){lab_old_handlers[i]=asic_evt_set_handler(lab_events[i],gpu_error,(void*)(uintptr_t)i);asic_evt_enable(lab_events[i],ASIC_IRQ_DEFAULT);}
    init_headers();if(!fontmem){lab_stats.fatal_error++;return_to_test_list("FONT TEXTURE FAILED",1);return;}
    bump_on=test==3||test==4||test==6||test==7;extra_on=test==7;wire_on=0;walk_mode=0;flashlight=0;zoom=5.8f;inspect_height=2.3f;turn=.27f;light_angle=lab_light_angle=-.7f;light_y=3.8f;room_id=0;model_material=1;model_viewmodel=0;lab_projection=0;lab_spin=0;
    if(test>=5&&test<13&&test!=10&&test!=12)lab_load_subject();
    if(test==12){lab_model=7;lab_lod=0;lab_load_subject();bump_on=0;}
    if(test==11){load_mesh_slot(&lab_room,"/cd/rooms/dungeon/mesh.bin");load_material(3,"/cd/rooms/dungeon",256,256,0,0);}
    if(test>=13)lab_full_scene(test);
    lab_stats.passes=1+bump_on+extra_on;lab_stats.gpu_limit=lab_vertex_limit;lab_stats.opb_reserve=LAB_OPB_RESERVE;
}
static void reference_model(void){
    float s=sinf(turn+PI),c=cosf(turn+PI);V offset=vec(0,.77f,3.5f);model_material=1;
    for(uint32_t i=0;i<mesh.nf;i++){MF *f=&mesh.f[i];MV v[3]={mesh.v[f->a],mesh.v[f->b],mesh.v[f->c]};int alpha=(f->pad&1)&&tex[7].c,two_sided=alpha||(mesh.flags&2);
        for(int j=0;j<3;j++){v[j].p=add(rotate(v[j].p,s,c),offset);v[j].n=rotate(v[j].n,s,c);if(two_sided&&dot(v[j].n,sub(camera,v[j].p))<0)v[j].n=mul(v[j].n,-1);}
        int old_bump=bump_on;if(alpha)bump_on=0;CV cv[3];memset(cv,0,sizeof(cv));uint16_t ids[3]={f->a,f->b,f->c};
        for(int j=0;j<3;j++){cv[j].p=view(v[j].p);cv[j].u=v[j].u;cv[j].v=v[j].v;lighting(v[j].p,v[j].n,&cv[j].color,&cv[j].spec,&cv[j].bump);
            if(bump_on){V t=rotate(mesh_tangent[ids[j]].t,s,c),b=mul(cross(v[j].n,t),mesh_tangent[ids[j]].sign<0?-1:1);cv[j].bump|=bump_params(v[j].p,v[j].n,t,b);}}
        submit(v,rotate(f->t,s,c),rotate(f->bn,s,c),alpha?7:1,two_sided,cv);bump_on=old_bump;
    }tri_count+=mesh.nf;
}
static V lab_rotate_geometry(V p){V origin=vec(0,1.8f,3.5f);return add(origin,rotate(sub(p,origin),sinf(turn),cosf(turn)));}
static void build_lab_scene(void){
    ndraw=tri_count=0;update_camera();shading_environment=0;
    if(lab_test>=13){
        if(lab_test==15){museum_scene();return;}
        if(lab_test>=14)environment();
        if(lab_test>=16){encounter_draw();encounter_weapon();}
        else if(lab_test==14){render_model_instance(vec(1.2f,0,10+sinf(game_state.clock*.6f)*2),PI,.72f);}
        else imported_model();return;
    }
    if(lab_test==1){for(int k=0;k<2;k++){float x=k?.48f:-.28f,z=k?3.1f:3.8f;MV v[3]={{vec(x-1,.6f,z),vec(0,0,-1),0,0},{vec(x+1,.6f,z),vec(0,0,-1),1,0},{vec(x,3.1f,z),vec(0,0,-1),.5f,1}};for(int j=0;j<3;j++)v[j].p=lab_rotate_geometry(v[j].p);int first=ndraw;submit(v,vec(1,0,0),vec(0,1,0),0,1,NULL);for(int i=first;i<ndraw;i++)for(int j=0;j<3;j++)draws[i].v[j].argb=k?0xff43dc99:0xffd95f4a;}tri_count=2;}
    else if(lab_test>=2&&lab_test<=4)quad(lab_rotate_geometry(vec(-1.6f,.5f,3.5f)),rotate(vec(3.2f,0,0),sinf(turn),cosf(turn)),vec(0,2.8f,0),0);
    else if(lab_test==10){for(int i=0;i<850;i++){float z=3+i*.0008f;MV v[3]={{vec(-.2f,1.6f,z),vec(0,0,-1),0,0},{vec(.2f,1.6f,z),vec(0,0,-1),1,0},{vec(0,2.05f,z),vec(0,0,-1),.5f,1}};for(int j=0;j<3;j++){v[j].p=lab_rotate_geometry(v[j].p);v[j].n=rotate(v[j].n,sinf(turn),cosf(turn));}submit(v,rotate(vec(1,0,0),sinf(turn),cosf(turn)),vec(0,1,0),0,1,NULL);}tri_count=850;}
    else{
        if(lab_test==11){render_slot(&lab_room,3,vec(0,-.18f,9),PI,5.18f/3,1);}
        if(lab_projection)imported_model();else reference_model();
    }
}
static void lab_hud(void){
    rect(&ui_hdr,12,12,616,92,0xe508111a,9,0,0,0,0);text(24,18,"SECTOR 9 / HARDWARE LAB R5",0xffa6e2d2);text(24,39,lab_names[lab_test],0xffedf4ee);char s[128];
    snprintf(s,sizeof(s),"OPB %lu  ISP %lu  TA %lu  STRIP %lu  CD FAIL %lu",(unsigned long)lab_stats.opb_errors,(unsigned long)lab_stats.isp_errors,(unsigned long)lab_stats.ta_errors,(unsigned long)lab_stats.strip_errors,(unsigned long)lab_stats.file_failures);text(24,61,s,0xffffcfa0);
    snprintf(s,sizeof(s),"GPU %lu/%luKB +%d OPB  %lu TRI  %lu.%02lu FPS",(unsigned long)(lab_stats.gpu_bytes/1024),(unsigned long)(lab_vertex_limit/1024),LAB_OPB_RESERVE,(unsigned long)ndraw,(unsigned long)(lab_stats.fps100/100),(unsigned long)(lab_stats.fps100%100));text(24,82,s,0xff9db2bf);
    if(lab_exit_prompt){
        rect(&ui_hdr,90,194,460,88,0xff08111a,9,0,0,0,0);
        snprintf(s,sizeof(s),"LEAVE TEST %02d AND RETURN TO THE LIST?",lab_test);
        text(115,212,s,0xffedf4ee);
        text(115,248,"A  RETURN TO LIST     B  RESUME TEST",0xffa6e2d2);
        return;
    }
    rect(&ui_hdr,12,370,616,100,0xe508111a,9,0,0,0,0);
    if(lab_test>=14){
        if(lab_test==15){snprintf(s,sizeof(s),"EXHIBIT %02d/16 %s LOD %d",museum_current+1,catalog[museum_current<0?0:museum_current].name,lod+1);text(24,377,s,0xffd1dbd7);text(24,398,"Y/A WALK  X/B STRAFE  STICK LOOK",0xff9db2bf);text(24,420,"L LIGHT  R ROTATE EXHIBIT  DPAD LEFT LOD",0xffb5c8cf);text(24,444,"DPAD RIGHT PASSES  START EXIT PROMPT",0xffb5c8cf);return;}
        snprintf(s,sizeof(s),"%s  %d PASS  %.2f MB TEX / %lu KB FREE",walk_mode?"WALK":"INSPECT",1+bump_on+extra_on,texture_allocation()/1048576.0f,(unsigned long)(pvr_mem_available()/1024));text(24,377,s,0xffd1dbd7);
        text(24,398,walk_mode?"Y/A WALK  X/B STRAFE  STICK LOOK":"STICK ROTATE/ZOOM  A ROTATE  X MODEL  Y LOD",0xff9db2bf);
        text(24,420,lab_test>=16?"R FIRE  L LIGHT  DPAD DOWN RELOAD / LEFT WEAPON":"L WALK/INSPECT  R LIGHT  DPAD LEFT LOD / RIGHT MODEL",0xffb5c8cf);
        text(24,444,lab_test>=16?"DPAD UP TALK  RIGHT PASSES  START EXIT PROMPT":"DPAD DOWN PASSES  START EXIT PROMPT",0xffb5c8cf);
        if(lab_test>=16){snprintf(s,sizeof(s),"HP %d  AMMO %d  HITS %d",game_state.hp,game_state.ammo,game_state.hits);text(24,112,s,0xffa6e2d2);rect(&ui_hdr,315,239,10,2,hit_confirm_time>0?0xffffac65:0xff94d8cb,10,0,0,0,0);rect(&ui_hdr,319,235,2,10,0xff94d8cb,10,0,0,0,0);
            if(dialog_time>0){text(24,310,"THE GREEN KEEPER",0xffa6e2d2);text(24,333,dialog[2][dialog_line],0xffedf4ee);}}
        if(lab_budget)text(32,190,"GPU BUDGET GUARD - REDUCE PASSES",0xffffa76f);if(error_text[0])text(28,290,error_text,0xffffa76f);return;
    }
    if(lab_test<=4||lab_test==10){text(24,377,lab_test==10?"850 OVERLAPPING TRIANGLES / TILE STRESS":"GENERATED TEST GEOMETRY",0xffd1dbd7);snprintf(s,sizeof(s),"SUBMIT %d  %d PASS",lab_submission,1+bump_on);text(24,398,s,0xff9db2bf);text(24,420,"A ROTATE  STICK TURN  L/R CAMERA DISTANCE",0xffb5c8cf);text(24,444,"Y SUBMISSION METHOD  START EXIT PROMPT",0xffb5c8cf);return;}
    snprintf(s,sizeof(s),"%s  LOD %d  RAM CRC %08lx",mesh.v?catalog[lab_model].name:"TEST GEOMETRY",lab_lod+1,(unsigned long)lab_stats.model_payload_crc);text(24,377,s,0xffd1dbd7);
    snprintf(s,sizeof(s),"READER %d  SUBMIT %d  %s  %d PASS",asset_read_mode,lab_submission,lab_projection?"FTRV":"SCALAR",1+bump_on+extra_on);text(24,398,s,0xff9db2bf);
    text(24,420,"DPAD MODEL / LOD  X READER  Y SUBMIT  B MATRIX",0xffb5c8cf);text(24,444,"A ROTATE  L/R ZOOM  START EXIT PROMPT",0xffb5c8cf);
    if(lab_budget)text(40,190,"GPU BUDGET EXCEEDED - LOWER LOD",0xffffa76f);
    if(lab_message[0])text(28,333,lab_message,0xffffa76f);if(error_text[0])text(28,310,error_text,0xffffa76f);
}
static void lab_cycle_pass(void){int mode=bump_on?(extra_on?2:1):0;mode=(mode+1)%3;bump_on=mode>0;extra_on=mode==2;}
static void lab_full_input(cont_state_t *s,uint32_t pressed){
    if(lab_test==15){museum_input(s,pressed);return;}
    int left=s->ltrig>100,right_trigger=s->rtrig>100;
    if(lab_test>=16){
        if(s->rtrig>100)encounter_fire();if(left&&!lab_left_trigger)flashlight=!flashlight;
        if(pressed&CONT_DPAD_DOWN)encounter_reload();if(pressed&CONT_DPAD_LEFT)world_cycle_weapon();if(pressed&CONT_DPAD_RIGHT)lab_cycle_pass();
        if((pressed&CONT_DPAD_UP)&&room_id==2&&near_npc()>=0)world_interact();
    }else{
        if(left&&!lab_left_trigger){walk_mode=!walk_mode;camera.y=1.7f;yaw=pitch=0;}
        if(right_trigger&&!lab_right_trigger)flashlight=!flashlight;
        int reload=0;if((pressed&CONT_DPAD_RIGHT)||(!walk_mode&&(pressed&CONT_X))){lab_model=(lab_model+1)%model_count;lab_lod=0;reload=1;}
        if((pressed&CONT_DPAD_LEFT)||(!walk_mode&&(pressed&CONT_Y))){lab_lod=(lab_lod+1)%catalog[lab_model].lods;reload=1;}
        if((pressed&CONT_DPAD_DOWN)||(!walk_mode&&(pressed&CONT_B)))lab_cycle_pass();if(reload)lab_load_subject();
        if(!walk_mode){if(pressed&CONT_A)lab_spin=!lab_spin;turn+=s->joyx/128.0f*dt;zoom=clamp(zoom+s->joyy/128.0f*dt*2,2.3f,10);}
    }
    lab_left_trigger=left;lab_right_trigger=right_trigger;
    if(walk_mode){float ax=s->joyx/128.0f,ay=s->joyy/128.0f;if(fabsf(ax)<.15f)ax=0;if(fabsf(ay)<.15f)ay=0;yaw+=ax*dt*2.05f;pitch=clamp(pitch-ay*dt*1.65f,-1.15f,1.3f);
        float f=((s->buttons&CONT_Y)?1:0)-((s->buttons&CONT_A)?1:0),side=((s->buttons&CONT_B)?1:0)-((s->buttons&CONT_X)?1:0),gain=f&&side?.70710678f:1;
        V step=mul(vec(sinf(yaw)*f+cosf(yaw)*side,0,cosf(yaw)*f-sinf(yaw)*side),dt*2.7f*gain);if(!encounter_on||!blocks_enemy(add(camera,step)))move_camera(step);}
}
static void lab_input(cont_state_t *s){
    uint32_t pressed=s->buttons&~lab_buttons;lab_buttons=s->buttons;
    if(lab_menu){if(lab_checking){if(pressed&CONT_START)lab_checking=0;menu_dirty=1;return;}if(pressed&CONT_DPAD_DOWN)lab_choice=(lab_choice+1)%LAB_TEST_COUNT;if(pressed&CONT_DPAD_UP)lab_choice=(lab_choice+LAB_TEST_COUNT-1)%LAB_TEST_COUNT;if(pressed&CONT_A)start_test(lab_choice);if(pressed)menu_dirty=1;return;}
    if(lab_exit_prompt){
        if(lab_exit_prompt==LAB_EXIT_WAIT_RELEASE){
            if(!(s->buttons&(CONT_START|CONT_A|CONT_B)))lab_exit_prompt=LAB_EXIT_READY;
        }else if(pressed&CONT_B){
            lab_exit_prompt=LAB_EXIT_CLOSED;
        }else if(pressed&CONT_A){
            return_to_test_list("EXIT CONFIRMED",0);
        }
        lab_left_trigger=s->ltrig>100;lab_right_trigger=s->rtrig>100;
        return;
    }
    if(pressed&CONT_START){lab_exit_prompt=LAB_EXIT_WAIT_RELEASE;return;}
    if(lab_test>=14){lab_full_input(s,pressed);return;}
    int reload=0;if(pressed&CONT_DPAD_LEFT){lab_model=(lab_model+15)%16;lab_lod=0;reload=1;}if(pressed&CONT_DPAD_RIGHT){lab_model=(lab_model+1)%16;lab_lod=0;reload=1;}
    if(pressed&CONT_DPAD_UP){lab_lod=(lab_lod+1)%catalog[lab_model].lods;reload=1;}if(pressed&CONT_DPAD_DOWN){lab_lod=(lab_lod+catalog[lab_model].lods-1)%catalog[lab_model].lods;reload=1;}
    if(pressed&CONT_X){asset_read_mode=(asset_read_mode+1)%3;reload=1;}if(pressed&CONT_Y)lab_submission=(lab_submission+1)%3;if(pressed&CONT_B)lab_projection=!lab_projection;if(pressed&CONT_A)lab_spin=!lab_spin;
    if(reload&&lab_test>=5&&lab_test!=10){
        int want_high=lab_test<=9&&lab_model==4;
        if(want_high!=prefer_high_normals){int test=lab_test,projection=lab_projection;float angle=turn,distance=zoom;stop_gpu();start_test(test);lab_projection=projection;turn=angle;zoom=distance;}
        else lab_load_subject();
    }turn+=s->joyx/128.0f*dt;zoom=clamp(zoom+(s->ltrig-s->rtrig)/255.0f*dt*2,2.8f,10);
}
#ifdef S9_LABTEST
static int auto_stage=-1,auto_menu_age,auto_captured,auto_action_done,auto_input_age=-1;
static uint64_t auto_capture_until;
static const int auto_cases[][6]={
    #ifdef S9_LAVATEST
    {5,4,0,0,1,7},{6,4,0,0,1,7},{6,4,0,0,1,8},{6,4,1,0,1,7},{15,4,0,0,1,9},{6,4,0,0,1,10},{6,4,0,0,1,11}
    #else
    {1,2,0,0,0,0},{2,2,0,0,0,0},{3,2,0,0,0,0},{4,2,0,0,0,0},
    {5,2,0,0,0,0},{5,8,0,0,0,0},{5,8,0,0,0,1},{6,2,0,0,0,0},{7,2,0,0,0,0},
    {8,7,0,0,0,0},{8,7,0,1,0,0},{8,7,0,2,0,0},
    {9,2,0,0,0,0},{9,2,0,0,1,0},{9,2,0,0,2,0},{10,2,0,0,0,0},
    {11,2,0,0,0,0},{12,7,0,0,0,0},{5,9,2,0,0,0},{5,1,0,0,0,0},
    {13,5,0,0,0,1},{14,0,0,0,0,1},{15,2,0,0,0,1},{16,3,0,0,0,1},{17,9,0,0,0,1},
    {6,8,0,0,1,0},{6,8,0,0,1,1},{7,4,0,0,1,1},
    {17,3,0,0,1,2},{17,3,0,0,1,3},{15,2,0,0,1,4},{15,2,0,0,1,5},
    {1,2,0,0,1,6},{2,2,0,0,1,6},{3,2,0,0,1,6},{4,2,0,0,1,6},{10,2,0,0,1,6},
    {5,4,0,0,1,7},{6,4,0,0,1,7},{6,4,0,0,1,8},{6,4,1,0,1,7},{15,4,0,0,1,9}
    #endif
};
static void lab_capture(int sequence){
    if(lab_gpu)pvr_wait_render_done();uint8_t *pixels=NULL;size_t n=vid_screen_shot_data(&pixels);
    if(pixels&&n==640*480*3){memcpy(dc_captures[0],pixels,n);dc_capture_sizes[0]=n;capture_telemetry=telemetry;capture_telemetry.capture_sequence=sequence;lab_stats.captures=sequence;telemetry.capture_sequence=sequence;}free(pixels);
}
static void next_auto_stage(void){
    if(lab_gpu)stop_gpu();auto_stage++;auto_captured=auto_action_done=0;auto_input_age=-1;
    if(auto_stage<(int)(sizeof(auto_cases)/sizeof(auto_cases[0]))){const int *c=auto_cases[auto_stage];lab_model=c[1];lab_lod=c[2];asset_read_mode=c[3];lab_submission=c[4];room_clip_on=c[5]!=2;start_test(c[0]);lab_projection=c[5]!=0;
        if(c[5]==3){camera=vec(0,1.7f,2);yaw=pitch=0;game_state.saved_camera=camera;}
        if(c[5]==4){camera=vec(0,1.7f,49.8f);yaw=-.79f;}
        if(c[5]==5){camera=vec(0,1.7f,92);yaw=.7f;}
        if(c[5]==6)turn=1.2f;
        if(c[5]==7||c[5]==8||c[5]>=10){zoom=4.2f;inspect_height=2.5f;if(c[5]==8)lab_light_angle=.9f;}
        if(c[5]>=10){int side=tex[1].normal_size;uint16_t *flat_normal=malloc(side*side*2);if(flat_normal){for(int i=0;i<side*side;i++)flat_normal[i]=0xff00;upload_texture(flat_normal,tex[1].n,side*side*2);free(flat_normal);}lab_mask_only=c[5]==11;}
        if(c[5]==9){camera=vec(0,1.7f,27);yaw=-.9f;}
    }
    else{auto_menu_age=0;lab_choice=LAB_TEST_COUNT-1;menu_dirty=1;}
}
static void lab_auto_step(void){
    if(auto_stage==-1){if(++auto_menu_age==8){draw_software_menu();lab_capture(1);}if(auto_menu_age>=24&&!lab_checking)next_auto_stage();return;}
    if(auto_stage<(int)(sizeof(auto_cases)/sizeof(auto_cases[0]))){
        if(lab_test==16&&lab_age==14&&!auto_action_done){V d=norm(sub(add(game_state.enemy[0].p,vec(0,1.15f,0)),camera));yaw=atan2f(d.x,d.z);pitch=atan2f(d.y,sqrtf(d.x*d.x+d.z*d.z));game_state.cooldown=0;encounter_fire();auto_action_done=1;}
        if(lab_test==17&&lab_age==12&&!auto_action_done){world_interact();dialog_line=0;auto_action_done=1;}
        if(lab_test==15&&auto_cases[auto_stage][5]==1&&lab_age>=4&&lab_age<15&&auto_input_age!=lab_age){cont_state_t step={0};step.buttons=CONT_Y;museum_input(&step,0);auto_input_age=lab_age;}
        int capture_age=lab_test>=13?16:8,end_age=lab_test>=13?20:10;
        if(lab_age>=capture_age&&!auto_captured){lab_capture(auto_stage+2);auto_captured=1;auto_capture_until=timer_us_gettime64()+400000;}if(lab_age>=end_age&&timer_us_gettime64()>=auto_capture_until)next_auto_stage();}
    else if(++auto_menu_age==10){draw_software_menu();lab_capture(sizeof(auto_cases)/sizeof(auto_cases[0])+2);lab_stats.fatal_error+=(lab_fault!=0);}
}
#endif
int main(void){
    vid_set_mode(DM_640x480,PM_RGB565);size_t bytes;uint16_t *font=load_file("/cd/font.rgb",&bytes);if(!font)return 1;
    for(unsigned y=0;y<256;y++)for(unsigned x=0;x<256;x++)cpu_font[y*256+x]=font[spread(y)|(spread(x)<<1)];free(font);
    FILE *f=fopen("/cd/models.txt","r");if(!f)return 1;fscanf(f,"%d\n",&model_count);for(int i=0;i<model_count&&i<16;i++)fscanf(f,"%23s %d %79[^\n]\n",catalog[i].dir,&catalog[i].lods,catalog[i].name);fclose(f);
    f=fopen("/cd/labcrc.txt","r");if(f){while(lab_file_count<512&&fscanf(f,"%103s %lu %lx %lx",lab_files[lab_file_count].path,(unsigned long*)&lab_files[lab_file_count].bytes,(unsigned long*)&lab_files[lab_file_count].whole,(unsigned long*)&lab_files[lab_file_count].payload)==4)lab_file_count++;fclose(f);}asset_verify_hook=verify_asset;
    draws=memalign(32,MAX_TRI*sizeof(DT));if(!draws)return 1;lab_stats.magic=0x53394c42;lab_stats.in_menu=1;lab_stats.gpu_limit=LAB_VERTEX_LIMIT;lab_stats.opb_reserve=LAB_OPB_RESERVE;telemetry.magic=0x53394443;telemetry.ready=1;telemetry.models=model_count;lab_fps_time=lab_previous=timer_us_gettime64();
    if(!lab_file_count){lab_stats.file_failures++;snprintf(lab_message,sizeof(lab_message),"DISC CHECK MANIFEST MISSING");}
    #ifdef S9_LABTEST
    lab_checking=1;lab_check_index=0;
    #endif
    for(;;){uint64_t now=timer_us_gettime64();dt=clamp((now-lab_previous)/1000000.0f,.001f,.08f);lab_previous=now;
        #ifdef S9_LABTEST
        lab_auto_step();
        if(auto_captured&&timer_us_gettime64()<auto_capture_until){thd_sleep(1);continue;}
        #else
        maple_device_t *device=maple_enum_type(0,MAPLE_FUNC_CONTROLLER);cont_state_t *state=device?maple_dev_status(device):NULL;if(state)lab_input(state);
        #endif
        if(lab_menu){if(menu_dirty){draw_software_menu();menu_dirty=0;}if(lab_checking){size_t n;void *p=load_file(lab_files[lab_check_index].path,&n);if(p)free(p);else lab_stats.file_failures++;lab_check_index++;menu_dirty=1;if(lab_check_index==lab_file_count){lab_checking=0;lab_stats.completed_mask|=1;lab_stats.tests_completed++;}}thd_sleep(16);}
        else{
            if(lab_fault){return_to_test_list(NULL,1);continue;}
            if(pvr_check_ready()<0){
                if(!lab_ta_wait_us)lab_ta_wait_us=now;
                else if(now-lab_ta_wait_us>3000000){lab_stats.fatal_error++;return_to_test_list("PVR HUNG (TA BUSY > 3S)",1);continue;}
                thd_sleep(1);continue;
            }
            lab_ta_wait_us=0;
            if(pvr_wait_ready()<0){lab_stats.fatal_error++;return_to_test_list("PVR WAIT TIMEOUT",1);continue;}
            if(!lab_exit_prompt&&lab_test==15)museum_update();
            if(!lab_exit_prompt&&lab_test>=14){
                #ifdef S9_LABTEST
                if(lab_test==17&&(auto_cases[auto_stage][5]==1||auto_cases[auto_stage][5]==2)){game_state.clock=.75f;pulse=.5f;}
                else
                #endif
                {if(encounter_on)encounter_update();else game_state.clock+=dt;pulse=.5f+.5f*sinf(game_state.clock*1.4f);}
            }
            if(!lab_exit_prompt&&lab_spin)turn+=dt*.55f;light_angle=lab_light_angle;projected_vertices=0;uint64_t geometry_start=timer_us_gettime64();build_lab_scene();uint64_t geometry_end=timer_us_gettime64();telemetry.geometry_us=geometry_end-geometry_start;telemetry.system_checks=projected_vertices;
            uint32_t packed=0;for(int i=0;i<ndraw;i++)packed+=material_is_cutout(draws[i].mat)?96:(1+bump_on+(extra_on&&tex[draws[i].mat].s?1:0))*96;
            lab_budget=packed+128*1024>lab_vertex_limit;if(lab_budget)lab_stats.budget_refusals++;
            pvr_scene_begin();if(lab_submission==2)pvr_dr_init(&lab_dr_state);pvr_list_begin(PVR_LIST_OP_POLY);
            if(!lab_budget){if(lab_test==1){pvr_poly_cxt_t ctx;pvr_poly_hdr_t hdr;pvr_poly_cxt_col(&ctx,PVR_LIST_OP_POLY);ctx.gen.culling=PVR_CULLING_NONE;pvr_poly_compile(&hdr,&ctx);lab_submit(&hdr,sizeof(hdr));for(int i=0;i<ndraw;i++)lab_submit(draws[i].v,96);}else draw_geometry(0);}
            pvr_list_finish();pvr_list_begin(PVR_LIST_PT_POLY);if(!lab_budget)draw_geometry(3);pvr_list_finish();pvr_list_begin(PVR_LIST_TR_POLY);if(!lab_budget){if(bump_on&&lab_test!=3&&!lab_mask_only)draw_geometry(1);if(extra_on)draw_geometry(2);}if(lab_test>=14&&lab_test!=15)lamps();if(lab_test==15)museum_labels();lab_hud();pvr_list_finish();pvr_scene_finish();
            lab_stats.rendered_frames++;lab_age++;pvr_stats_t stats;if(!pvr_get_stats(&stats)){lab_stats.gpu_bytes=stats.vtx_buffer_used;lab_stats.gpu_max_bytes=stats.vtx_buffer_used_max;}
            if(!(lab_age%30))check_mesh_ram();
            #ifdef S9_LABTEST
            int completion_age=8;
            #else
            int completion_age=30;
            #endif
            if(lab_age==completion_age){lab_stats.completed_mask|=1u<<lab_test;lab_stats.tests_completed++;}
            lab_stats.vram_free=pvr_mem_available();lab_stats.triangles=ndraw;
        }
        lab_stats.frame=++lab_frames;lab_stats.submission=lab_submission;lab_stats.reader=asset_read_mode;lab_stats.projection=lab_projection;lab_stats.passes=1+bump_on+extra_on;lab_fps_frames++;
        if(now-lab_fps_time>=1000000){lab_stats.fps100=(uint64_t)lab_fps_frames*100000000/(now-lab_fps_time);lab_fps_frames=0;lab_fps_time=now;}
        telemetry.frame=lab_frames;telemetry.source_triangles=tri_count;telemetry.visible_triangles=ndraw;telemetry.fps100=lab_stats.fps100;telemetry.errors=lab_stats.fatal_error;telemetry.texture_bytes=lab_gpu?texture_allocation():0;
    }
}
