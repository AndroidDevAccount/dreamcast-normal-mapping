/* Sector 9: Salvage. Native SH-4 transforms and PowerVR2 S/R bump rendering.
 * No software framebuffer, browser, recorded frames, or replacement textures.
 */
#include <kos.h>
#include <math.h>
#include <dc/asic.h>
#include <dc/fmath.h>
#include <dc/matrix.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <malloc.h>
KOS_INIT_FLAGS(INIT_DEFAULT);
/* PowerVR2 silicon latches OPB_OUTOFMEM when KOS writes TA_OL_LIMIT before
 * TA_LIST_INIT on Buffer 1 -> Buffer 0 switches. Clear only that transient latch. */
extern void __real_pvr_sync_reg_buffer(void);
void __wrap_pvr_sync_reg_buffer(void){
    int irq=irq_disable();
    uint32_t opb_bit=1u<<(ASIC_EVT_PVR_OPB_OUTOFMEM&0xff);
    uint32_t was_set=(*(volatile uint32_t*)ASIC_ACK_C)&opb_bit;
    __real_pvr_sync_reg_buffer();
    if(!was_set){*(volatile uint32_t*)ASIC_ACK_C=opb_bit;(void)(*(volatile uint32_t*)ASIC_ACK_C);}
    irq_restore(irq);
}
#define PI 3.14159265359f
#define MAX_TRI 23000
#define MAX_MODELS 16
#define fmaxf(a,b) ((a)>(b)?(a):(b))
#define fminf(a,b) ((a)<(b)?(a):(b))
typedef struct {float x,y,z;} V;
typedef struct {V p,n;float u,v;} MV;
typedef struct {uint16_t a,b,c,pad;V t,bn;} MF;
typedef struct {V p;float u,v;uint32_t color,spec,bump,env_uv;uint8_t torch;} CV;
typedef struct {pvr_vertex_t v[3];uint32_t bump[3],spec[3],env_uv[3];uint8_t mat,torch[3];} DT;
typedef struct {pvr_ptr_t c,n,s; pvr_poly_hdr_t base,bump,color,spec;int size,normal_size;} Tex;
typedef struct {MV *v;MF *f;uint32_t nv,nf,bytes,flags;} Mesh;
typedef struct {V t;float sign;} Tangent;
typedef struct {MV v[4];V n,t,b,center;int two_sided,mat;} StaticQuad;
typedef struct {char dir[24],name[80];int lods;} Catalog;
typedef struct {
    uint32_t magic,ready,frame,stage,fps100,source_triangles,visible_triangles,
    submitted_triangles,texture_bytes,mesh_bytes,passes,bump,extra,wire,lod,
    model,models,loads,captures,errors,overflow;
    float camera_x,camera_z,light_x,light_z;
    uint32_t render_us,free_vram,geometry_us,gpu_wait_us,submit_us,ui_us,capture_sequence,system_checks;
} Telemetry;
volatile Telemetry telemetry;
#if defined(S9_TOURTEST) || defined(S9_WORLDTEST) || defined(S9_LABTEST)
volatile Telemetry capture_telemetry;
#endif
static Tex tex[32];static int material_reflection[32]={1,0,1,1,0,0,1,0,0,0,0,0};static pvr_ptr_t fontmem,glowmem,torchmem;
static pvr_poly_hdr_t flat,font_hdr,ui_hdr,glow_hdr,torch_hdr,torch_glow_hdr;
static Mesh mesh;static Catalog catalog[MAX_MODELS];static int model_count,model_id,lod;
static MV *mesh_world;static CV *mesh_cv;static uint8_t *mesh_lit;
static pvr_vertex_t *mesh_pv;static Tangent *mesh_tangent;
static uint16_t *mesh_position_ref;
static uint16_t *render_face_subset;static uint32_t render_subset_count,projected_vertices;static uint8_t *render_project_mark;
static int model_force_gouraud,gallery_environment,prefer_high_normals;
static volatile uint32_t texture_upload_checks,texture_upload_failures;
static int procedural_walk;static float walk_s[2],walk_c[2],walk_knee_s[2],walk_knee_c[2],walk_bob;
static volatile float procedural_motion_max;
static StaticQuad static_quads[1600];static int static_quad_count,capture_environment,static_environment_ready,static_environment_mode=-1,static_environment_room=-1,quad_two_sided=1;
static matrix_t screen_matrix __attribute__((aligned(32)));
static int shading_environment;
static float reflection_scale=1;
#ifdef pvr_prim
static pvr_vertex_t submit_chunk[255] __attribute__((aligned(32)));
#endif
static DT *draws;static int ndraw,tri_count,env_tris;
static int bump_on=1,extra_on=0,wire_on,walk_mode,flashlight=1,invert_look=1;
static int encounter_on=1,gallery_model=2;
static int room_id,model_material=1,model_viewmodel,weapon_kind;
static int pause_mode,menu_choice;
static float room_length=28,room_height=4.8f,door_cooldown;
static void menu_draw(void),menu_input(cont_state_t *s,uint32_t pressed),menu_resume(void);
static void __attribute__((unused)) world_environment(void);static void world_characters(void),world_update(void),world_interact(void),world_cycle_weapon(void),world_weapon(void),world_hud(void),world_gallery(int entering),world_initialize(void);
static void world_move(V step),world_load(int next,int from_end);
typedef struct {V p;int on;float broken_time;} Fixture;
static Fixture fixtures[4]={{{-1.6f,4.42f,1},1,0},{{1.6f,4.42f,7},1,0},{{-1.6f,4.42f,13},1,0},{{1.6f,4.42f,19},1,0}};
static float selected_power=1,selected_falloff=.14f;static V selected_color={.86f,.90f,.96f};
static int selected_is_torch;
static V flashlight_position;static float gun_flash;
static void encounter_start(int reset),encounter_update(void),encounter_draw(void),encounter_weapon(void),encounter_hud(void),encounter_lamps(void),encounter_fire(void),encounter_reload(void),encounter_reset(void);
static MV animated_vertex(uint32_t index);static V animated_position(uint32_t index);static int animation_active;
static int blocks_enemy(V p);
static float turn=.3f,zoom=4.8f,inspect_height=2.35f,light_angle=-0.7f,light_y=3.8f,yaw,pitch;
static V camera={0,2.3f,-2.8f},right,up,forward,light;
static uint64_t last_time,fps_time;static uint32_t fps_frames;static float dt=1.0f/60;
static uint32_t last_buttons;static float pulse;static char error_text[96];
static int asset_read_mode;static void (*asset_verify_hook)(const char*,const void*,size_t);
#if defined(S9_AUTOTEST) || defined(S9_TOURTEST) || defined(S9_ENCOUNTERTEST) || defined(S9_WORLDTEST) || defined(S9_LABTEST)
#if defined(S9_TOURTEST) || defined(S9_WORLDTEST) || defined(S9_LABTEST)
#define CAPTURE_COUNT 1
#else
#define CAPTURE_COUNT 4
#endif
uint8_t dc_captures[CAPTURE_COUNT][640*480*3];
volatile uint32_t dc_capture_sizes[CAPTURE_COUNT];
static void capture(int i){uint8_t *p=NULL;pvr_wait_ready();size_t s=vid_screen_shot_data(&p);if(p&&s==640*480*3){memcpy(dc_captures[i],p,s);dc_capture_sizes[i]=s;telemetry.captures|=1u<<i;}free(p);}
#endif
static V vec(float x,float y,float z){return(V){x,y,z};}
static V add(V a,V b){return vec(a.x+b.x,a.y+b.y,a.z+b.z);}
static V sub(V a,V b){return vec(a.x-b.x,a.y-b.y,a.z-b.z);}
static V mul(V a,float s){return vec(a.x*s,a.y*s,a.z*s);}
static float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
static V cross(V a,V b){return vec(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);}
static float clamp(float a,float lo,float hi){return a<lo?lo:a>hi?hi:a;}
static V norm(V a){float d=fmaxf(dot(a,a),0.000001f);return mul(a,frsqrt(d));}
static float fast_angle(float y,float x){float ay=fabsf(y)+1e-8f,r,a;if(x>=0){r=(x-ay)/(x+ay);a=PI*.25f;}else{r=(x+ay)/(ay-x);a=PI*.75f;}a+=(.1963f*r*r-.9817f)*r;return y<0?-a:a;}
static V rotate(V p,float s,float c){return vec(c*p.x+s*p.z,p.y,-s*p.x+c*p.z);}
#include "pose_rig.h"
static uint32_t rgb(float r,float g,float b){return 0xff000000|((int)clamp(r*255,0,255)<<16)|((int)clamp(g*255,0,255)<<8)|(int)clamp(b*255,0,255);}
static uint32_t pack_uv(float u,float v){union{float f;uint32_t i;} a={.f=u},b={.f=v};return(a.i&0xffff0000)|(b.i>>16);}
static float unpack_u(uint32_t uv){union{float f;uint32_t i;} p={.i=uv&0xffff0000};return p.f;}
static float unpack_v(uint32_t uv){union{float f;uint32_t i;} p={.i=uv<<16};return p.f;}
static void reflection_vertex(V p,V n,CV *cv){
    cv->env_uv=0;if(!extra_on)return;
    V eye=norm(sub(camera,p));float ne=dot(n,eye);V r=sub(mul(n,2*ne),eye);
    cv->env_uv=pack_uv(.5f+.45f*r.x,.5f-.45f*r.y);
    float fresnel=1-fabsf(ne);fresnel=fresnel*fresnel*fresnel;
    float intensity=(.32f+.6f*fresnel)*reflection_scale;
    cv->spec=rgb(intensity*.8f,intensity*.91f,intensity);
}
static void fail(const char *s){snprintf(error_text,sizeof(error_text),"%s",s);telemetry.errors++;printf("S9 ERROR %s\n",s);}
static void *load_file(const char *name,size_t *size){
    FILE *f=fopen(name,"rb");if(!f){fail(name);return NULL;}fseek(f,0,SEEK_END);long len=ftell(f);rewind(f);
    if(len<0||len>8*1024*1024){fclose(f);fail("Asset size exceeds memory budget");return NULL;}
    void *p=asset_read_mode?memalign(32,len+64):malloc(len+64);size_t got=0;
    if(p){while(got<(size_t)len){size_t count=asset_read_mode==2?fminf((size_t)32768,(size_t)len-got):(size_t)len-got;size_t n=fread((char*)p+got,1,count,f);got+=n;if(n!=count)break;}}
    if(!p||got!=(size_t)len){free(p);fclose(f);fail("Asset read failed");return NULL;}
    memset((char*)p+len,0xa7,64);fclose(f);if(asset_verify_hook)asset_verify_hook(name,p,len);*size=len;return p;
}
static void upload_texture(const void *source,pvr_ptr_t target,size_t bytes){
    /* This SDK's sq_cpy fast path advances a uint32_t pointer by a byte count
     * between 1 MiB chunks. Keep each transfer below that boundary instead of
     * changing the proven shared SDK. Both pointers advance in bytes here. */
    for(size_t offset=0;offset<bytes;offset+=256*1024){size_t count=bytes-offset;if(count>256*1024)count=256*1024;
        pvr_txr_load((const uint8_t*)source+offset,(uint8_t*)target+offset,count);}
    if(bytes>=1024*1024){const uint32_t *expected=source;const volatile uint32_t *actual=target;texture_upload_checks++;
        for(size_t word=0;word<bytes/4;word++)if(expected[word]!=actual[word]){texture_upload_failures++;fail("Texture VRAM readback mismatch");break;}}
}
static pvr_ptr_t load_txr(const char *name,int bytes){
    size_t s;void *p=load_file(name,&s);if(!p)return NULL;
    if(s!=(size_t)bytes){free(p);fail("Texture size mismatch");return NULL;}
    pvr_ptr_t m=pvr_mem_malloc(bytes);if(m)upload_texture(p,m,bytes);else fail("VRAM allocation failed");free(p);return m;
}
static int normal_texture_size(const char *name){
    FILE *f=fopen(name,"rb");if(!f)return 512;fseek(f,0,SEEK_END);long bytes=ftell(f);fclose(f);
    return bytes==1024*1024*2?1024:512;
}
static void make_headers(Tex *t,int specsize){
    pvr_poly_cxt_t c;
    pvr_poly_cxt_txr(&c,PVR_LIST_OP_POLY,PVR_TXRFMT_RGB565|PVR_TXRFMT_TWIDDLED,t->size,t->size,t->c,PVR_FILTER_BILINEAR);
    c.gen.culling=PVR_CULLING_NONE;pvr_poly_compile(&t->base,&c);
    int normal_size=t->normal_size?t->normal_size:t->size;
    /* Bilinear filtering eliminates PS1-style blocky pixelation on close-up normal-mapped characters. */
    pvr_poly_cxt_txr(&c,PVR_LIST_OP_POLY,PVR_TXRFMT_BUMP|PVR_TXRFMT_TWIDDLED,normal_size,normal_size,t->n,PVR_FILTER_BILINEAR);
    c.gen.culling=PVR_CULLING_NONE;c.gen.specular=PVR_SPECULAR_ENABLE;c.gen.alpha=PVR_ALPHA_DISABLE;
    c.txr.env=PVR_TXRENV_DECAL;c.blend.src=PVR_BLEND_ONE;c.blend.dst=PVR_BLEND_ZERO;pvr_poly_compile(&t->bump,&c);
    pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_RGB565|PVR_TXRFMT_TWIDDLED,t->size,t->size,t->c,PVR_FILTER_BILINEAR);
    c.gen.culling=PVR_CULLING_NONE;c.gen.alpha=PVR_ALPHA_DISABLE;c.txr.env=PVR_TXRENV_MODULATE;
    c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.depth.write=PVR_DEPTHWRITE_DISABLE;c.blend.src=PVR_BLEND_DESTCOLOR;c.blend.dst=PVR_BLEND_ZERO;pvr_poly_compile(&t->color,&c);
    if(t->s){pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_RGB565|PVR_TXRFMT_TWIDDLED,specsize,specsize,t->s,PVR_FILTER_BILINEAR);
        c.gen.culling=PVR_CULLING_NONE;c.gen.alpha=PVR_ALPHA_DISABLE;c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.depth.write=PVR_DEPTHWRITE_DISABLE;
        c.blend.src=PVR_BLEND_ONE;c.blend.dst=PVR_BLEND_ONE;pvr_poly_compile(&t->spec,&c);}
}
static int cutout_material(int base){return base>=16?base:base==1?7:base==4?8:base==5?9:-1;}
static int material_is_cutout(int id){return (id>=7&&id<=9)||id>=16;}
static void load_cutout(int base,const char *filename,int size){
    int id=cutout_material(base);if(id<0)return;Tex *t=&tex[id];if(t->c)pvr_mem_free(t->c);memset(t,0,sizeof(*t));
    FILE *f=fopen(filename,"rb");if(!f)return;fclose(f);t->size=size;t->c=load_txr(filename,size*size*2);
    pvr_poly_cxt_t c;pvr_poly_cxt_txr(&c,PVR_LIST_PT_POLY,PVR_TXRFMT_ARGB1555|PVR_TXRFMT_TWIDDLED,size,size,t->c,PVR_FILTER_BILINEAR);
    c.gen.culling=PVR_CULLING_NONE;c.txr.env=PVR_TXRENV_MODULATEALPHA;pvr_poly_compile(&t->base,&c);
}
static uint16_t *position_references(Mesh *m){
    uint16_t *refs=malloc(m->nv*2);uint32_t capacity=1;while(capacity<m->nv*2)capacity<<=1;
    uint32_t *table=calloc(capacity,4);if(!refs||!table){free(refs);free(table);return NULL;}
    for(uint32_t i=0;i<m->nv;i++){uint32_t bits[3];memcpy(bits,&m->v[i].p,12);uint32_t h=(bits[0]*73856093u^bits[1]*19349663u^bits[2]*83492791u)&(capacity-1);
        while(table[h]&&memcmp(&m->v[table[h]-1].p,&m->v[i].p,12))h=(h+1)&(capacity-1);
        if(!table[h])table[h]=i+1;refs[i]=table[h]-1;
    }free(table);return refs;
}
static void tag_cutout(Mesh *m,Tangent *t){for(uint32_t i=0;i<m->nf;i++)if(m->f[i].pad&1){uint16_t ids[3]={m->f[i].a,m->f[i].b,m->f[i].c};for(int j=0;j<3;j++)if(fabsf(t[ids[j]].sign)<1.5f)t[ids[j]].sign*=2;}}
static void unload_model(void){
    if(tex[1].c)pvr_mem_free(tex[1].c);if(tex[1].n)pvr_mem_free(tex[1].n);if(tex[1].s)pvr_mem_free(tex[1].s);
    if(tex[7].c)pvr_mem_free(tex[7].c);memset(&tex[7],0,sizeof(Tex));
    memset(&tex[1],0,sizeof(Tex));free(mesh.v);free(mesh_world);free(mesh_cv);free(mesh_lit);free(mesh_pv);free(mesh_tangent);free(mesh_position_ref);mesh_position_ref=NULL;mesh_world=NULL;mesh_cv=NULL;mesh_lit=NULL;mesh_pv=NULL;mesh_tangent=NULL;memset(&mesh,0,sizeof(mesh));
}
static void load_model(void){
    pvr_wait_ready();unload_model();char path[128];size_t size;
    snprintf(path,sizeof(path),encounter_on?"/cd/encounter/zombie.bin":"/cd/%s/l%d.bin",catalog[model_id].dir,lod);
    uint32_t *raw=load_file(path,&size);if(!raw)return;
    if(size<16||memcmp(raw,"S9M1",4)){free(raw);fail("Invalid S9M model");return;}
    mesh.nv=raw[1];mesh.nf=raw[2];mesh.bytes=size;
    if(mesh.nv>65535||mesh.nf>40000||16+mesh.nv*sizeof(MV)+mesh.nf*sizeof(MF)!=size){free(raw);memset(&mesh,0,sizeof(mesh));fail("Invalid model bounds");return;}
    mesh.v=(MV*)raw; /* retain allocation base for freeing, then relocate the payload */
    mesh.flags=model_id==1?2:0;
    memmove(raw,(char*)raw+16,size-16);mesh.f=(MF*)((char*)raw+mesh.nv*sizeof(MV));
    mesh_world=malloc(mesh.nv*sizeof(MV));mesh_cv=calloc(mesh.nv,sizeof(CV));mesh_lit=malloc(mesh.nv);if(!mesh_world||!mesh_cv||!mesh_lit){fail("Model cache allocation failed");return;}
    mesh_pv=memalign(32,mesh.nv*sizeof(pvr_vertex_t));mesh_tangent=calloc(mesh.nv,sizeof(Tangent));
    V *bitangent=calloc(mesh.nv,sizeof(V));if(!mesh_pv||!mesh_tangent||!bitangent){free(bitangent);fail("Projection cache allocation failed");return;}
    for(uint32_t i=0;i<mesh.nf;i++){MF f=mesh.f[i];uint16_t ids[3]={f.a,f.b,f.c};for(int j=0;j<3;j++){int id=ids[j];mesh_tangent[id].t=add(mesh_tangent[id].t,f.t);bitangent[id]=add(bitangent[id],f.bn);}}
    for(uint32_t i=0;i<mesh.nv;i++){V n=mesh.v[i].n,t=mesh_tangent[i].t;t=norm(sub(t,mul(n,dot(t,n))));mesh_tangent[i].t=t;mesh_tangent[i].sign=dot(cross(n,t),bitangent[i])<0?-1:1;}free(bitangent);
    mesh_position_ref=position_references(&mesh);tag_cutout(&mesh,mesh_tangent);
    const char *ext[3]={"rgb","sr","rgb"};const char *pref[3]={"c","n","s"};pvr_ptr_t *dst[3]={&tex[1].c,&tex[1].n,&tex[1].s};
    for(int i=0;i<3;i++){snprintf(path,sizeof(path),"/cd/%s/%s%d.%s",catalog[model_id].dir,pref[i],lod,ext[i]);if(i==1&&prefer_high_normals&&model_id==4)snprintf(path,sizeof(path),"/cd/%s/h%d.sr",catalog[model_id].dir,lod);int side=i==2?256:i==1?normal_texture_size(path):512;if(i==1)tex[1].normal_size=side;*dst[i]=load_txr(path,side*side*2);}
    tex[1].size=512;make_headers(&tex[1],256);telemetry.loads++;
    snprintf(path,sizeof(path),"/cd/%s/a%d.argb",catalog[model_id].dir,lod);load_cutout(1,path,512);
    telemetry.model=model_id;telemetry.lod=lod;telemetry.mesh_bytes=mesh.bytes;
}
static V view(V p){p=sub(p,camera);return vec(dot(p,right),dot(p,up),dot(p,forward));}
static void update_camera(void){
    if(!walk_mode){camera=vec(0,inspect_height,-zoom+3.5f);forward=norm(sub(vec(0,inspect_height,3.5f),camera));}
    else forward=vec(sinf(yaw)*cosf(pitch),sinf(pitch),cosf(yaw)*cosf(pitch));
    right=norm(cross(vec(0,1,0),forward));up=cross(forward,right);
    float *m=(float*)screen_matrix;
    for(int axis=0;axis<3;axis++){float r=((float*)&right)[axis],u=((float*)&up)[axis],f=((float*)&forward)[axis];m[axis*4]=430*r+320*f;m[axis*4+1]=-430*u+240*f;m[axis*4+2]=f;m[axis*4+3]=f;}
    m[12]=-430*dot(camera,right)-320*dot(camera,forward);m[13]=430*dot(camera,up)-240*dot(camera,forward);m[14]=m[15]=-dot(camera,forward);
    mat_load(&screen_matrix);
    selected_power=1;selected_color=vec(.86f,.90f,.96f);reflection_scale=1;
    light=vec(sinf(light_angle)*3.6f,light_y,3.5f-cosf(light_angle)*3.6f);
    if(walk_mode&&flashlight)light=add(camera,add(mul(right,-.26f),mul(up,-.14f)));
    /* Place flashlight origin behind & left of camera so close zombies never slip behind the light
     * while the left-hand angle sweeps dramatic 3D normal-map relief across muscles and masks. */
    flashlight_position=add(camera,add(add(mul(right,-.26f),mul(up,-.14f)),mul(forward,-.35f)));
}
static int room_has_divider(int id){return id==1;}
static int room_is_stone(int id){return id==3||id==4;}
static V push_out_actors(V p);
static int hub_looked_spoke(void);
static float smooth_ax,smooth_ay;
static void select_surface_light(V p){
    if(!encounter_on){selected_is_torch=0;return;}
    float best=0;selected_power=0;selected_falloff=.14f;selected_is_torch=0;
    selected_color=vec(.85f,.9f,1);light=flashlight_position;
    V lamp_col=room_id==0?vec(.86f,.95f,1.0f):room_id==4?vec(1.0f,.44f,.22f):room_id==3?vec(1.0f,.78f,.46f):room_id==5?vec(.56f,.82f,1.0f):room_id==6?vec(.94f,.76f,1.0f):room_id==2?vec(.90f,.95f,1.0f):vec(1.0f,.85f,.66f);
    float lamp_power=room_id==0?1.80f:room_id==4?1.90f:room_id==3?1.75f:room_id==1?1.55f:1.75f;
    for(int i=0;i<4;i++)if(fixtures[i].on){
        V lp=fixtures[i].p;if(room_has_divider(room_id)&&(p.z<10.7f)!=(lp.z<10.7f)){float t=(10.7f-p.z)/(lp.z-p.z);V portal=add(p,mul(sub(lp,p),t));if(fabsf(portal.x)>1.6f||portal.y>3.4f)continue;}
        float score=lamp_power/(1+dot(sub(lp,p),sub(lp,p))*.14f);if(score>best){best=score;light=lp;selected_power=lamp_power;selected_color=lamp_col;selected_is_torch=0;}}
    if(flashlight||gun_flash>0){
        V to=sub(p,flashlight_position);float d=dot(to,to);
        /* Wide smooth directional check so panels and close zombies NEVER snap off or black out. */
        float facing=dot(norm(to),forward);
        float wide_cone=clamp((facing+.25f)/1.25f,0.28f,1.0f);
        float strength=gun_flash>0?5.5f:3.8f;
        float score=strength*wide_cone/(1+d*.032f);
        if(score>best){best=score;light=flashlight_position;selected_power=strength;selected_falloff=.032f;selected_color=gun_flash>0?vec(1,.78f,.42f):vec(.95f,.98f,1);selected_is_torch=1;}
    }
    reflection_scale=clamp(best*1.2f,0,1);
}
static void lighting(V p,V n,uint32_t *base,uint32_t *spec,uint32_t *bp){
    V l=sub(light,p);float dist=dot(l,l);l=mul(l,frsqrt(fmaxf(dist,0.000001f)));
    float power=selected_power/(1.0f+dist*(encounter_on?selected_falloff:.022f));
    if(encounter_on&&selected_is_torch){
        /* True 3D spotlight cone in the bump pass (with a soft 0.14 spill floor so large wall
         * tiles never snap black up close); the projected cookie modulates on top by N*L. */
        float c=clamp((dot(mul(l,-1),forward)-.45f)*(1.0f/.55f),0.14f,1.0f);
        power*=c;
    }else if(!encounter_on&&walk_mode&&flashlight){
        float cone=clamp((dot(mul(l,-1),forward)-.65f)/.35f,0,1);
        power*=cone*cone;
    }
    float nl=dot(n,l),nz=clamp(nl,0,1);
    uint32_t ambient=encounter_on?18:48;
    /* PowerVR2 silicon computes k1 + k2*sin(S) + k3*cos(S)*cos(R-Q) in 8-bit wraparound.
     * Clamping strength <= (252 - ambient)/255 guarantees k1 + hypot(k2, k3) <= 252 (no black blotches).
     * Tilting elevation (nz_bump = nz * 0.66) drives strong k3 = 0.75 directional bump relief
     * so muscles, scars, stone bricks, and face details pop dramatically in 3D under the flashlight. */
    float max_strength=(252.0f-(float)ambient)*(1.0f/255.0f);
    float strength=fminf(.95f*power,max_strength);
    float nz_bump=nz*0.66f;
    int k2=(int)(255.0f*strength*nz_bump);
    int k3=nl<-.06f?0:(int)(255.0f*strength*fsqrt(fmaxf(0.0f,1.0f-nz_bump*nz_bump)));
    uint32_t limit=253u-ambient;
    if((uint32_t)(k2*k2+k3*k3)>limit*limit){k2=(k2*248)>>8;k3=(k3*248)>>8;}
    *bp=(ambient<<24)|((uint32_t)clamp(k2,0,255)<<16)|((uint32_t)clamp(k3,0,255)<<8);
    *base=rgb(selected_color.x,selected_color.y,selected_color.z);*spec=0xff000000;
    if(!bump_on){float diffuse=nz*power;float emergency=fmaxf(0,dot(n,norm(sub(vec(3,3,5),p))))*pulse*0.12f;
        *base=encounter_on?rgb(.05f+diffuse*selected_color.x,.05f+diffuse*selected_color.y,.06f+diffuse*selected_color.z):rgb(.19f+diffuse*.85f+emergency,.22f+diffuse*.87f,.26f+diffuse*.91f);}
    if(!extra_on||shading_environment)return;
    V eye=norm(sub(camera,p)),half=norm(add(eye,l));float nh=fmaxf(0,dot(n,half));float h2=nh*nh,h4=h2*h2,h8=h4*h4;
    float shine=h8*h8*power*.9f;float rim=1-fabsf(dot(n,eye));rim=rim*rim*rim*.23f*(encounter_on?reflection_scale:1);
    float sky=(.06f+clamp(n.y,0,1)*.20f)*(encounter_on?reflection_scale:1);
    *spec=rgb(shine+rim*.3f+sky*.65f,shine*.91f+rim*.65f+sky*.85f,shine*.76f+rim+sky);
}
static uint8_t torch_irradiance(V p,V n){
    if(!encounter_on||(!flashlight&&gun_flash<=0))return 0;
    V tl=sub(flashlight_position,p);float td2=dot(tl,tl);
    V tdir=mul(tl,frsqrt(fmaxf(td2,0.000001f)));
    float tnl=clamp(dot(n,tdir),0.0f,1.0f);
    if(tnl<=0.001f)return 0;
    float tspot=clamp((dot(mul(tdir,-1.0f),forward)-0.45f)*(1.0f/0.55f),0.0f,1.0f);
    float gain=gun_flash>0?5.2f:3.4f;
    float irrad=tnl*tspot*(gain/(0.40f+0.16f*td2));
    return (uint8_t)clamp(irrad*127.5f,0.0f,255.0f);
}
static uint32_t bump_params(V p,V normal,V tangent,V bitangent){
    V l=sub(light,p);float q=fast_angle(dot(l,bitangent),dot(l,tangent));if(q<0)q+=2*PI;
    return (int)(q*255/(2*PI));
}
static CV mix(CV a,CV b,float t){CV r=a;r.p=add(a.p,mul(sub(b.p,a.p),t));r.u=a.u+(b.u-a.u)*t;r.v=a.v+(b.v-a.v)*t;
    uint32_t c=0,s=0,bp=0;for(int sh=0;sh<32;sh+=8){c|=(uint32_t)((int)((a.color>>sh)&255)+((int)((b.color>>sh)&255)-(int)((a.color>>sh)&255))*t)<<sh;
        s|=(uint32_t)((int)((a.spec>>sh)&255)+((int)((b.spec>>sh)&255)-(int)((a.spec>>sh)&255))*t)<<sh;
        bp|=(uint32_t)((int)((a.bump>>sh)&255)+((int)((b.bump>>sh)&255)-(int)((a.bump>>sh)&255))*t)<<sh;}r.color=c;r.spec=s;r.bump=bp;r.env_uv=pack_uv(unpack_u(a.env_uv)+(unpack_u(b.env_uv)-unpack_u(a.env_uv))*t,unpack_v(a.env_uv)+(unpack_v(b.env_uv)-unpack_v(a.env_uv))*t);r.torch=(uint8_t)(a.torch+(b.torch-a.torch)*t);return r;}
static void emit_tri(CV a,CV b,CV c,int mat,uint32_t bp){
    if(ndraw>=MAX_TRI){telemetry.overflow++;return;}
    CV q[3]={a,b,c};DT *d=&draws[ndraw];d->mat=mat;
    float xmin=10000,xmax=-10000,ymin=10000,ymax=-10000;
    for(int j=0;j<3;j++){pvr_vertex_t *v=&d->v[j];float iz=1/q[j].p.z;v->flags=j==2?PVR_CMD_VERTEX_EOL:PVR_CMD_VERTEX;
        v->x=320+q[j].p.x*430*iz;v->y=240-q[j].p.y*430*iz;v->z=iz;
        v->u=q[j].u;v->v=q[j].v;v->argb=q[j].color;v->oargb=0;d->spec[j]=q[j].spec;d->env_uv[j]=q[j].env_uv;d->bump[j]=(q[j].bump&0xffffff00)|(bp==256?(q[j].bump&255):(bp&255));d->torch[j]=q[j].torch;
        xmin=fminf(xmin,v->x);xmax=fmaxf(xmax,v->x);ymin=fminf(ymin,v->y);ymax=fmaxf(ymax,v->y);}
    int q0=d->bump[0]&255,q1=d->bump[1]&255,q2=d->bump[2]&255,lo=q0,hi=q0;if(q1<lo)lo=q1;if(q2<lo)lo=q2;if(q1>hi)hi=q1;if(q2>hi)hi=q2;
    if(hi-lo>128){uint32_t angle=(q0+((((q1-q0+128)&255)-128)+(((q2-q0+128)&255)-128))/3)&255;for(int j=0;j<3;j++)d->bump[j]=(d->bump[j]&0xffffff00)|angle;}
    if(xmax<0||xmin>640||ymax<0||ymin>480)return;
    if(fabsf((d->v[1].x-d->v[0].x)*(d->v[2].y-d->v[0].y)-(d->v[1].y-d->v[0].y)*(d->v[2].x-d->v[0].x))<.015f)return;
    ndraw++;
}
static void submit(MV *v,V t,V b,int mat,int two_sided,const CV *cached){
    if(!cached&&!two_sided){V face=cross(sub(v[1].p,v[0].p),sub(v[2].p,v[0].p));if(dot(face,sub(camera,v[0].p))<0)return;}
    V normal=v[0].n;
    int flip=two_sided&&dot(normal,sub(camera,v[0].p))<0;if(flip)normal=mul(normal,-1);
    V center=mul(add(add(v[0].p,v[1].p),v[2].p),1.0f/3);
    uint32_t bp=cached&&mat==1?256:bump_on?bump_params(center,normal,t,b):0;CV in[6],out[6];int count=3;
    for(int i=0;i<3;i++){if(cached)in[i]=cached[i];else{in[i].p=view(v[i].p);in[i].u=v[i].u;in[i].v=v[i].v;V n=flip?mul(v[i].n,-1):v[i].n;lighting(v[i].p,n,&in[i].color,&in[i].spec,&in[i].bump);in[i].torch=torch_irradiance(v[i].p,n);in[i].env_uv=0;if(mat!=1)reflection_vertex(v[i].p,n,&in[i]);}}
    // Clip the near plane instead of dropping triangles when walking through a doorway.
    int n=0;for(int i=0;i<count;i++){CV a=in[i],c=in[(i+1)%count];int ia=a.p.z>=.12f,ic=c.p.z>=.12f;
        if(ia)out[n++]=a;if(ia!=ic)out[n++]=mix(a,c,(.12f-a.p.z)/(c.p.z-a.p.z));}
    for(int i=1;i+1<n;i++)emit_tri(out[0],out[i],out[i+1],mat,bp);
}
static void quad(V p,V u,V v,int material){
    V n=norm(cross(u,v)),t=norm(u),b=norm(v);MV q[4]={{p,n,0,0},{add(p,u),n,1,0},{add(p,v),n,0,1},{add(add(p,u),v),n,1,1}};
    if(capture_environment){if(static_quad_count>=1600){fail("Static geometry cache overflow");return;}StaticQuad *s=&static_quads[static_quad_count++];memcpy(s->v,q,sizeof(q));s->n=n;s->t=t;s->b=b;s->center=add(p,mul(add(u,v),.5f));s->two_sided=quad_two_sided;s->mat=material;return;}
    MV a[3]={q[0],q[1],q[2]},c[3]={q[2],q[1],q[3]};submit(a,t,b,material,1,NULL);submit(c,t,b,material,1,NULL);tri_count+=2;
}
static void box(V p,V s,int mat){
    int old=quad_two_sided;quad_two_sided=0;
    quad(add(p,vec(0,s.y,0)),vec(s.x,0,0),vec(0,-s.y,0),mat);quad(add(p,vec(0,0,s.z)),vec(s.x,0,0),vec(0,s.y,0),mat);
    quad(p,vec(0,0,s.z),vec(0,s.y,0),mat);quad(add(p,vec(s.x,s.y,0)),vec(0,0,s.z),vec(0,-s.y,0),mat);
    quad(add(p,vec(0,s.y,s.z)),vec(s.x,0,0),vec(0,0,-s.z),mat);quad(p,vec(s.x,0,0),vec(0,0,s.z),mat);quad_two_sided=old;
}
static void metal_pipe(float x,float y,float z,float radius,float length){
    for(int i=0;i<10;i++){float a=i*2*PI/10,b=(i+1)*2*PI/10;V p=vec(x+cosf(a)*radius,y+sinf(a)*radius,z);
        quad(p,vec((cosf(b)-cosf(a))*radius,(sinf(b)-sinf(a))*radius,0),vec(0,0,length),0);}
}
static void service_robot(void){
    // Original jointed maintenance droid; downloaded exhibits retain their source poses.
    float z=14.5f+sinf(telemetry.frame*.012f)*3,step=sinf(telemetry.frame*.10f)*.26f;
    box(vec(-.35f,1.0f,z-.22f),vec(.7f,.8f,.44f),0);box(vec(-.23f,1.85f,z-.20f),vec(.46f,.4f,.4f),0);
    for(int i=0;i<2;i++){float x=i?.18f:-.36f,phase=i?step:-step;
        box(vec(x,.15f,z+phase-.15f),vec(.18f,.9f,.23f),0);box(vec(x-.03f,.05f,z+phase-.32f),vec(.24f,.15f,.44f),0);
        box(vec(i?.4f:-.57f,1.0f,z-phase-.1f),vec(.17f,.65f,.2f),0);}
}
static void quad_pts(V a,V b,V c,V d,int material){
    V u=sub(b,a),v=sub(c,a);V n=norm(cross(u,v)),t=norm(u),bn=norm(v);
    MV q[4]={{a,n,0,0},{b,n,1,0},{c,n,0,1},{d,n,1,1}};
    if(capture_environment){if(static_quad_count>=1600){fail("Static geometry cache overflow");return;}StaticQuad *s=&static_quads[static_quad_count++];memcpy(s->v,q,sizeof(q));s->n=n;s->t=t;s->b=bn;s->center=mul(add(add(a,b),add(c,d)),.25f);s->two_sided=quad_two_sided;s->mat=material;return;}
    MV tri0[3]={q[0],q[1],q[2]},tri1[3]={q[2],q[1],q[3]};submit(tri0,t,bn,material,1,NULL);submit(tri1,t,bn,material,1,NULL);tri_count+=2;
}
static void build_hub_environment(void){
    /* 12-sided Circular Central Hub Rotunda with 6 recessed spoke portals every 60 degrees */
    const float R=9.0f,Rm=4.5f,Ri=1.45f,H=5.2f;
    for(int k=0;k<12;k++){
        float a0=(k-0.5f)*(PI/6.0f),a1=(k+0.5f)*(PI/6.0f),am=k*(PI/6.0f);
        float s0=sinf(a0),c0=cosf(a0),s1=sinf(a1),c1=cosf(a1),sm=sinf(am),cm=cosf(am);
        /* Two concentric floor rings and ceiling rings for smooth 3D flashlight lighting */
        quad_pts(vec(s0*Ri,0,c0*Ri),vec(s1*Ri,0,c1*Ri),vec(s0*Rm,0,c0*Rm),vec(s1*Rm,0,c1*Rm),0);
        quad_pts(vec(s0*Rm,0,c0*Rm),vec(s1*Rm,0,c1*Rm),vec(s0*R,0,c0*R),vec(s1*R,0,c1*R),0);
        quad_pts(vec(s0*Ri,H,c0*Ri),vec(s1*Ri,H,c1*Ri),vec(s0*Rm,H,c0*Rm),vec(s1*Rm,H,c1*Rm),0);
        quad_pts(vec(s0*Rm,H,c0*Rm),vec(s1*Rm,H,c1*Rm),vec(s0*R,H,c0*R),vec(s1*R,H,c1*R),0);
        /* Vertical structural rib column at each of the 12 perimeter vertices */
        box(vec(s0*R-.16f,0,c0*R-.16f),vec(.32f,H,.32f),0);
        if((k&1)==0){
            /* Spoke doorway bay: left pier, right pier, upper lintel, and 1.8m recessed tunnel! */
            V pL=vec(s0*R,0,c0*R),pR=vec(s1*R,0,c1*R);
            V dL=add(mul(pL,.74f),mul(pR,.26f)),dR=add(mul(pL,.26f),mul(pR,.74f));
            V out=vec(sm*1.8f,0,cm*1.8f);
            V dLo=add(dL,out),dRo=add(dR,out);
            /* Left & right piers (2 courses) + header lintel above doorway (y=3.4..H) */
            quad_pts(pL,dL,add(pL,vec(0,1.7f,0)),add(dL,vec(0,1.7f,0)),0);
            quad_pts(add(pL,vec(0,1.7f,0)),add(dL,vec(0,1.7f,0)),add(pL,vec(0,3.4f,0)),add(dL,vec(0,3.4f,0)),0);
            quad_pts(dR,pR,add(dR,vec(0,1.7f,0)),add(pR,vec(0,1.7f,0)),0);
            quad_pts(add(dR,vec(0,1.7f,0)),add(pR,vec(0,1.7f,0)),add(dR,vec(0,3.4f,0)),add(pR,vec(0,3.4f,0)),0);
            quad_pts(add(pL,vec(0,3.4f,0)),add(pR,vec(0,3.4f,0)),add(pL,vec(0,H,0)),add(pR,vec(0,H,0)),0);
            /* Recessed spoke alcove tunnel walls, floor, ceiling, and back portal gate */
            quad_pts(dL,dLo,add(dL,vec(0,3.4f,0)),add(dLo,vec(0,3.4f,0)),0);
            quad_pts(dRo,dR,add(dRo,vec(0,3.4f,0)),add(dR,vec(0,3.4f,0)),0);
            quad_pts(dL,dR,dLo,dRo,0);
            quad_pts(add(dL,vec(0,3.4f,0)),add(dR,vec(0,3.4f,0)),add(dLo,vec(0,3.4f,0)),add(dRo,vec(0,3.4f,0)),0);
            quad_pts(dLo,dRo,add(dLo,vec(0,3.4f,0)),add(dRo,vec(0,3.4f,0)),0);
        }else{
            /* Solid perimeter wall bay: 3 vertical tiled courses */
            for(int h=0;h<3;h++){
                float y0=h*(H/3.0f),y1=(h+1)*(H/3.0f);
                quad_pts(vec(s0*R,y0,c0*R),vec(s1*R,y0,c1*R),vec(s0*R,y1,c0*R),vec(s1*R,y1,c1*R),0);
            }
        }
    }
    /* Central compass dais in the middle of the rotunda */
    box(vec(-1.15f,0,-1.15f),vec(2.3f,.34f,2.3f),0);
    box(vec(-.72f,.34f,-.72f),vec(1.44f,.14f,1.44f),0);
    for(int i=0;i<4;i++){V p=fixtures[i].p;box(add(p,vec(-.45f,.08f,-.45f)),vec(.9f,.18f,.9f),0);}
    env_tris=tri_count;
}
static void build_environment(void){
    if(encounter_on&&room_id==0){build_hub_environment();return;}
    // Tiled 256x256 normal-mapped panels keep lighting local, FPS high, and walls razor-sharp across all 6 spokes.
    int mat=(encounter_on&&room_is_stone(room_id))?3:0;
    int has_divider=!encounter_on||room_has_divider(room_id);
    int room=(camera.z>12)?1:0;
    float z0=(has_divider&&room&&forward.z>=0)?11:-5,z1=(has_divider&&!room&&forward.z<0)?11:23;
    if(capture_environment){z0=-5;z1=23;}
    for(float z=z0;z<z1;z+=2){
        quad(vec(-4,0,z),vec(8,0,0),vec(0,0,2),mat);
        for(int h=0;h<3;h++){quad(vec(-4,h*1.6f,z),vec(0,0,2),vec(0,1.6f,0),mat);quad(vec(4,h*1.6f,z+2),vec(0,0,-2),vec(0,1.6f,0),mat);}
        quad(vec(-4,4.8f,z),vec(8,0,0),vec(0,0,2),mat);
        if(room_is_stone(room_id)&&encounter_on){
            /* Heavy carved stone columns every 4 meters + vaulted stone lintels */
            if(((int)(z+5))%4==0){
                box(vec(-4,0,z),vec(.42f,4.8f,.42f),mat);box(vec(3.58f,0,z),vec(.42f,4.8f,.42f),mat);
                box(vec(-4,4.25f,z),vec(8.0f,.55f,.42f),mat);
            }
        }else{
            float rib=(encounter_on&&room_id==2)?.26f:.18f;
            box(vec(-4,0,z),vec(rib,4.8f,rib),mat);box(vec(4.0f-rib,0,z),vec(rib,4.8f,rib),mat);
            if(encounter_on&&room_id==5&&((int)(z+5))%4==0)box(vec(-4,4.35f,z),vec(8.0f,.45f,.24f),mat);
        }
    }
    if(!(encounter_on&&room_is_stone(room_id))){metal_pipe(-3.6f,4.2f,z0,.16f,z1-z0);metal_pipe(3.6f,3.8f,z0,.2f,z1-z0);}
    if(!encounter_on){box(vec(-1.65f,0,2.0f),vec(3.3f,.65f,3),0);box(vec(-1.45f,.65f,2.2f),vec(2.9f,.1f,2.6f),0);}
    if(encounter_on&&room_id==4){box(vec(-1.35f,0,7.65f),vec(2.7f,.55f,2.7f),mat);}
    if(encounter_on&&room_id==5){box(vec(-.75f,0,5.75f),vec(1.5f,.85f,1.5f),mat);}
    if(has_divider){
        box(vec(-4,0,10.7f),vec(2.4f,4.8f,.3f),mat);box(vec(1.6f,0,10.7f),vec(2.4f,4.8f,.3f),mat);box(vec(-1.6f,3.4f,10.7f),vec(3.2f,1.4f,.3f),mat);
    }
    // Subdivided 4x3 end walls + visible return airlock frame at entrance (z=-5)
    for(int ix=0;ix<4;ix++)for(int iy=0;iy<3;iy++){
        quad(vec(-4+ix*2.0f,iy*1.6f,-5),vec(2,0,0),vec(0,1.6f,0),mat);
        quad(vec(-4+ix*2.0f,iy*1.6f,23),vec(2,0,0),vec(0,1.6f,0),mat);
    }
    box(vec(-1.7f,0,-5.0f),vec(.28f,3.3f,.35f),mat);box(vec(1.42f,0,-5.0f),vec(.28f,3.3f,.35f),mat);box(vec(-1.7f,3.15f,-5.0f),vec(3.4f,.35f,.35f),mat);
    for(int i=0;i<4;i++){V p=fixtures[i].p;box(add(p,vec(-.58f,.08f,-.23f)),vec(1.16f,.17f,.46f),mat);}
    if(z1>13&&!capture_environment&&!encounter_on)service_robot();
    env_tris=tri_count;
}
#include "renderer_fast.h"
#include "resources.h"
static void draw_geometry(int pass){
    int last=-1;
#ifdef pvr_prim
    int count=0;
    for(int i=0;i<ndraw;i++){DT *d=&draws[i];Tex *t=&tex[d->mat];
        if(material_is_cutout(d->mat)!=(pass==3))continue;
        if(pass==2&&!t->s)continue;
        telemetry.submitted_triangles++;
        if(last!=d->mat){if(count){pvr_prim(submit_chunk,count*sizeof(pvr_vertex_t));count=0;}const pvr_poly_hdr_t *h=pass==3?&t->base:pass==0?(bump_on?&t->bump:&t->base):pass==1?&t->color:&t->spec;pvr_prim(h,sizeof(*h));last=d->mat;}
        for(int j=0;j<3;j++){pvr_vertex_t *v=&submit_chunk[count++];*v=d->v[j];
            if(pass==0&&bump_on){v->argb=0;v->oargb=d->bump[j];}
            if(pass==1){v->argb=d->v[j].argb;v->oargb=0;}
            if(pass==2){v->argb=d->spec[j];v->oargb=0;if(material_reflection[d->mat]){v->u=unpack_u(d->env_uv[j]);v->v=unpack_v(d->env_uv[j]);}}}
        if(count==255){pvr_prim(submit_chunk,count*sizeof(pvr_vertex_t));count=0;}
    }
    if(count)pvr_prim(submit_chunk,count*sizeof(pvr_vertex_t));
#else
    pvr_dr_state_t dr;pvr_dr_init(&dr);
    for(int i=0;i<ndraw;i++){DT *d=&draws[i];Tex *t=&tex[d->mat];
        if(material_is_cutout(d->mat)!=(pass==3))continue;
        if(pass==2&&!t->s)continue;
        telemetry.submitted_triangles++;
        if(last!=d->mat){
            const pvr_poly_hdr_t *h=pass==3?&t->base:pass==0?(bump_on?&t->bump:&t->base):pass==1?&t->color:&t->spec;
            pvr_poly_hdr_t *dst=(pvr_poly_hdr_t*)pvr_dr_target(dr);*dst=*h;pvr_dr_commit(dst);
            last=d->mat;
        }
        for(int j=0;j<3;j++){
            pvr_vertex_t *v=(pvr_vertex_t*)pvr_dr_target(dr);*v=d->v[j];
            if(pass==0&&bump_on){v->argb=0;v->oargb=d->bump[j];}
            else if(pass==1){v->argb=d->v[j].argb;v->oargb=0;}
            else if(pass==2){v->argb=d->spec[j];v->oargb=0;if(material_reflection[d->mat]){v->u=unpack_u(d->env_uv[j]);v->v=unpack_v(d->env_uv[j]);}}
            pvr_dr_commit(v);
        }
    }
#endif
}
static void draw_flashlight_cookie(void){
    if(!torchmem||!encounter_on||(!flashlight&&gun_flash<=0))return;
    const float cx=314.0f,cy=246.0f,inv_d=1.0f/390.0f;
#ifndef pvr_prim
    pvr_dr_state_t dr;pvr_dr_init(&dr);
#endif
    /* True 3D normal-aware flashlight using ONLY multiplicative DESTCOLOR+ONE on top of the
     * PowerVR2 normal-mapped framebuffer — modulated per-vertex by d->torch[j] (N*L * cone * 1/d^2).
     * Never paints a flat 2D white sticker over shadowed sides or distant walls!
     * Layer 0: primary 3D spotlight boost (up to 2x).
     * Layer 1: close-range 3D overdrive (up to 4x strictly on close front-facing surfaces). */
    for(int layer=0;layer<2;layer++){
        int header_sent=0;
        for(int i=0;i<ndraw;i++){
            DT *d=&draws[i];
            if(d->mat==2||d->mat==6||material_is_cutout(d->mat))continue;
            if(layer==0){if((d->torch[0]|d->torch[1]|d->torch[2])==0)continue;}
            else{if(d->torch[0]<=128&&d->torch[1]<=128&&d->torch[2]<=128)continue;}
            pvr_vertex_t *p0=&d->v[0],*p1=&d->v[1],*p2=&d->v[2];
            float zmax=fmaxf(p0->z,fmaxf(p1->z,p2->z));
            if(zmax<0.02f)continue;
            if(zmax<0.55f&&((p0->x<80&&p1->x<80&&p2->x<80)||(p0->x>568&&p1->x>568&&p2->x>568)||
               (p0->y<10&&p1->y<10&&p2->y<10)||(p0->y>478&&p1->y>478&&p2->y>478)))continue;
            if(!header_sent){
#ifndef pvr_prim
                pvr_poly_hdr_t *hd=(pvr_poly_hdr_t*)pvr_dr_target(dr);*hd=torch_hdr;pvr_dr_commit(hd);
#else
                pvr_prim(&torch_hdr,sizeof(torch_hdr));
#endif
                header_sent=1;
            }
            for(int j=0;j<3;j++){
                pvr_vertex_t v=d->v[j];
                v.u=clamp(0.5f+(v.x-cx)*inv_d,-0.25f,1.25f);
                v.v=clamp(0.5f+(v.y-cy)*inv_d,-0.25f,1.25f);
                int tv=d->torch[j];
                int amt=layer==0?(tv>=128?255:(tv<<1)):(tv<=128?0:((tv-128)<<1));
                if(amt>255)amt=255;
                int br=amt,bg=gun_flash>0?(amt*215)>>8:amt,bb=gun_flash>0?(amt*130)>>8:amt;
                v.argb=0xff000000|(br<<16)|(bg<<8)|bb;
                v.oargb=0;
#ifndef pvr_prim
                pvr_vertex_t *dst=(pvr_vertex_t*)pvr_dr_target(dr);*dst=v;pvr_dr_commit(dst);
#else
                pvr_prim(&v,sizeof(v));
#endif
            }
        }
    }
}
static uint32_t spread_bits(uint32_t x){x=(x|(x<<8))&0x00ff00ff;x=(x|(x<<4))&0x0f0f0f0f;x=(x|(x<<2))&0x33333333;return (x|(x<<1))&0x55555555;}
static void build_torch_cookie(void){
    uint16_t *buf=memalign(32,128*128*2);if(!buf)return;
    for(uint32_t y=0;y<128;y++){
        float dy=((float)y-63.5f)*(1.0f/62.0f);
        for(uint32_t x=0;x<128;x++){
            float dx=((float)x-63.5f)*(1.0f/62.0f);
            float r2=dx*dx+dy*dy,r=fsqrt(r2);
            float val=0.0f;
            if(r<0.97f){
                float t=1.0f-r/0.97f;
                /* Smooth natural diffuse spotlight falloff (no artificial 2D ring/sticker edge) */
                val=clamp(powf(t,1.45f)*1.10f,0.0f,1.0f);
            }
            if(x==0||y==0||x==127||y==127)val=0.0f;
            uint32_t c=(uint32_t)(val*15.0f+0.5f);
            buf[spread_bits(y)|(spread_bits(x)<<1)]=(c<<12)|(c<<8)|(c<<4)|c;
        }
    }
    torchmem=pvr_mem_malloc(128*128*2);
    if(torchmem){
        upload_texture(buf,torchmem,128*128*2);
        pvr_poly_cxt_t c;
        pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_ARGB4444|PVR_TXRFMT_TWIDDLED,128,128,torchmem,PVR_FILTER_BILINEAR);
        c.gen.culling=PVR_CULLING_NONE;
        c.txr.uv_clamp=PVR_UVCLAMP_UV;
        c.txr.env=PVR_TXRENV_MODULATE;
        c.depth.comparison=PVR_DEPTHCMP_GEQUAL;
        c.depth.write=PVR_DEPTHWRITE_DISABLE;
        c.blend.src=PVR_BLEND_DESTCOLOR;
        c.blend.dst=PVR_BLEND_ONE;
        pvr_poly_compile(&torch_hdr,&c);
        c.blend.src=PVR_BLEND_ONE;
        c.blend.dst=PVR_BLEND_ONE;
        pvr_poly_compile(&torch_glow_hdr,&c);
    }
    free(buf);
}
static V push_out_box(V p,float x0,float x1,float z0,float z1,float r){
    float ex0=x0-r,ex1=x1+r,ez0=z0-r,ez1=z1+r;
    if(p.x>ex0&&p.x<ex1&&p.z>ez0&&p.z<ez1){
        float dl=p.x-ex0,dr=ex1-p.x,db=p.z-ez0,df=ez1-p.z;
        float m=dl;int edge=0;
        if(dr<m){m=dr;edge=1;}if(db<m){m=db;edge=2;}if(df<m){m=df;edge=3;}
        if(edge==0)p.x=ex0;else if(edge==1)p.x=ex1;else if(edge==2)p.z=ez0;else p.z=ez1;
    }
    return p;
}
static V push_out_circle(V p,V c,float r){
    float dx=p.x-c.x,dz=p.z-c.z,d2=dx*dx+dz*dz;
    if(d2<r*r){
        if(d2<0.0001f){p.z-=r;return p;}
        float inv=r*frsqrt(d2);p.x=c.x+dx*inv;p.z=c.z+dz*inv;
    }
    return p;
}
static V resolve_collision(V p){
    if(encounter_on&&room_id==0){
        /* Circular Hub Rotunda: clean clearance inside 12-sided walls + sliding AABB around central dais */
        p=push_out_box(p,-1.15f,1.15f,-1.15f,1.15f,0.42f);
        float r2=p.x*p.x+p.z*p.z;
        if(r2>8.05f*8.05f){float inv=8.05f*frsqrt(r2);p.x*=inv;p.z*=inv;}
        return p;
    }
    float xlim=(encounter_on&&room_is_stone(room_id))?3.15f:3.30f;
    p.x=clamp(p.x,-xlim,xlim);p.z=clamp(p.z,-4.35f,22.10f);
    if(!encounter_on)p=push_out_box(p,-1.65f,1.65f,2.0f,5.0f,0.38f);
    if(!encounter_on||room_has_divider(room_id)){
        p=push_out_box(p,-4.0f,-1.6f,10.7f,11.0f,0.35f);
        p=push_out_box(p,1.6f,4.0f,10.7f,11.0f,0.35f);
    }
    if(encounter_on&&room_id==4)p=push_out_box(p,-1.35f,1.35f,7.65f,10.35f,0.40f);
    if(encounter_on&&room_id==5)p=push_out_box(p,-0.75f,0.75f,5.75f,7.25f,0.38f);
    if(encounter_on)p=push_out_actors(p);
    /* Final outer wall clamp so an actor can never push the player through a wall */
    p.x=clamp(p.x,-xlim,xlim);p.z=clamp(p.z,-4.35f,22.10f);
    if(!encounter_on||room_has_divider(room_id)){
        p=push_out_box(p,-4.0f,-1.6f,10.7f,11.0f,0.35f);
        p=push_out_box(p,1.6f,4.0f,10.7f,11.0f,0.35f);
    }
    return p;
}
static void move_camera(V step){
    /* Substep large movements so low-FPS frames can never tunnel through walls or doors */
    int sub=1;float len2=step.x*step.x+step.z*step.z;
    if(len2>0.22f*0.22f)sub=(int)(fsqrt(len2)/0.20f)+1;
    if(sub>6)sub=6;
    V ds=mul(step,1.0f/(float)sub);
    for(int s=0;s<sub;s++){
        camera=resolve_collision(add(camera,ds));
        if(encounter_on&&door_cooldown<=0){
            if(room_id==0){
                for(int sp=0;sp<6;sp++){
                    float a=sp*(PI/3.0f);float dx=camera.x-sinf(a)*8.25f,dz=camera.z-cosf(a)*8.25f;
                    if(dx*dx+dz*dz<1.95f*1.95f){world_load(sp+1,0);return;}
                }
            }else if(fabsf(camera.x)<1.8f&&camera.z<-3.95f){
                world_load(0,room_id);return;
            }
        }
    }
}
static void rect(const pvr_poly_hdr_t *h,float x,float y,float w,float height,uint32_t color,float z,float u,float v,float uw,float vh){
    pvr_prim(h,sizeof(*h));for(int i=0;i<4;i++){pvr_vertex_t p={0};p.flags=i==3?PVR_CMD_VERTEX_EOL:PVR_CMD_VERTEX;p.x=x+(i&1?w:0);p.y=y+(i&2?height:0);p.z=z;p.u=u+(i&1?uw:0);p.v=v+(i&2?vh:0);p.argb=color;pvr_prim(&p,sizeof(p));}
}
static void text(float x,float y,const char *s,uint32_t color){
    while(*s){unsigned c=(unsigned char)*s++;if(c>=32&&c<128){int i=c-32;rect(&font_hdr,x,y,12,18,color,10,(i%16)/16.0f,(i/16)*24/256.0f,12/256.0f,18/256.0f);}x+=9;}
}
static void line(pvr_vertex_t a,pvr_vertex_t b){
    float dx=b.x-a.x,dy=b.y-a.y,len=sqrtf(dx*dx+dy*dy);if(len<.1f)return;dx*=.4f/len;dy*=.4f/len;
    pvr_vertex_t p[4] __attribute__((aligned(32)))={a,b,a,b};p[0].x-=dy;p[0].y+=dx;p[1].x-=dy;p[1].y+=dx;p[2].x+=dy;p[2].y-=dx;p[3].x+=dy;p[3].y-=dx;
    for(int i=0;i<4;i++){p[i].z*=1.0004f;p[i].argb=0xff43c7b3;p[i].oargb=0;p[i].flags=i==3?PVR_CMD_VERTEX_EOL:PVR_CMD_VERTEX;}pvr_prim(p,sizeof(p));
}
static void lamps(void){
    if(encounter_on){encounter_lamps();return;}
    for(int i=0;i<7;i++){V p=view(vec(i&1?3.75f:-3.75f,3.35f,-2+i*3.6f));if(p.z<.15f)continue;
        float x=320+p.x*430/p.z,y=240-p.y*430/p.z,r=90/p.z;
        uint32_t tint=rgb(.7f+pulse*.3f,.045f,.018f);
        rect(&glow_hdr,x-r,y-r,r*2,r*2,tint,1/p.z,0,0,1,1);
        rect(&glow_hdr,x-r*.22f,y-r*.22f,r*.44f,r*.44f,0xffff4935,1/p.z,0,0,1,1);
    }
}
#include "encounter.h"
#include "worlds.h"
#include "pause_menu.h"
static void hud(void){
    if(encounter_on){encounter_hud();return;}
    rect(&ui_hdr,18,16,604,74,0xd50a1119,9,0,0,0,0);rect(&ui_hdr,18,392,604,72,0xd50a1119,9,0,0,0,0);
    text(30,22,"SECTOR 9 / SALVAGE",0xff9bdecc);char b[160];
    snprintf(b,sizeof(b),"%s  LOD %d  %s",catalog[model_id].name,lod+1,walk_mode?"WALK":"INSPECT");text(30,43,b,0xffdce4ea);
    snprintf(b,sizeof(b),"%2.1f FPS | %lu TRI | %d PASS | %.2f MB TEX",telemetry.fps100/100.0,(unsigned long)telemetry.visible_triangles,1+bump_on+extra_on,telemetry.texture_bytes/1048576.0);text(30,64,b,0xff98a8b3);
    text(30,400,"A NORMALS   B HIGHLIGHTS   X MODEL   Y LOD",0xffb9d3d9);
    text(30,420,walk_mode?"STICK WALK/TURN  L/R STRAFE  DPAD LOOK":"START WALK/INSPECT   DPAD LIGHT   L/R ZOOM",0xff8eabb5);
    text(30,440,walk_mode?"START INSPECT   L+R+B FLASHLIGHT":"L+R: DPAD PAN / Y WIREFRAME",0xff8eabb5);
    if(error_text[0])text(30,110,error_text,0xffff7265);
    if(walk_mode){rect(&ui_hdr,317,239,6,2,0xff9bdecc,10,0,0,0,0);rect(&ui_hdr,319,237,2,6,0xff9bdecc,10,0,0,0,0);}
}
static float shape_stick(float raw){
    float a=fabsf(raw);
    if(a<=0.18f)return 0.0f;
    float t=(a-0.18f)*(1.0f/0.82f);
    /* Quadratic precision curve: steady micro-aim near center, responsive at full deflection */
    float shaped=t*(0.26f+0.74f*t);
    return raw<0.0f?-shaped:shaped;
}
static void process_controls(cont_state_t *s){
    uint32_t pressed=s->buttons&~last_buttons;last_buttons=s->buttons;
    if(pause_mode){smooth_ax=smooth_ay=0;menu_input(s,pressed);return;}
    float step_dt=fminf(dt,0.05f);
    if(encounter_on){
        if(pressed&CONT_START){pause_mode=1;menu_choice=0;return;}
        if(s->rtrig>100)encounter_fire();static int previous_torch;int torch=s->ltrig>100;if(torch&&!previous_torch)flashlight=!flashlight;previous_torch=torch;
        if(pressed&CONT_DPAD_UP)world_interact();if(pressed&CONT_DPAD_DOWN)encounter_reload();
        if(pressed&CONT_DPAD_LEFT)world_cycle_weapon();if(pressed&CONT_DPAD_RIGHT){pause_mode=2;return;}
        float tx=shape_stick(s->joyx/128.0f),ty=shape_stick(s->joyy/128.0f);
        float blend=clamp(step_dt*14.0f,0.0f,1.0f);
        smooth_ax+=(tx-smooth_ax)*blend;smooth_ay+=(ty-smooth_ay)*blend;
        if(fabsf(smooth_ax)<0.002f)smooth_ax=0;if(fabsf(smooth_ay)<0.002f)smooth_ay=0;
        if(game_state.hp>0){
            yaw+=smooth_ax*step_dt*1.45f;
            pitch=clamp(pitch+(invert_look?smooth_ay:-smooth_ay)*step_dt*1.10f,-1.25f,1.35f);
            float fwd=((s->buttons&CONT_Y)?1:0)-((s->buttons&CONT_A)?1:0),side=((s->buttons&CONT_B)?1:0)-((s->buttons&CONT_X)?1:0);
            float gain=fwd&&side?.70710678f:1;V step=vec(sinf(yaw)*fwd+cosf(yaw)*side,0,cosf(yaw)*fwd-sinf(yaw)*side);move_camera(mul(step,step_dt*2.65f*gain));
        }
        return;
    }
    if(pressed&CONT_A)bump_on=!bump_on;if(pressed&CONT_B){if(s->ltrig>100&&s->rtrig>100)flashlight=!flashlight;else extra_on=!extra_on;}
    if(pressed&CONT_START){pause_mode=1;menu_choice=0;return;}
    if(pressed&CONT_X){model_id=(model_id+1)%model_count;lod=0;load_model();}
    if(pressed&CONT_Y){if(s->ltrig>100&&s->rtrig>100)wire_on=!wire_on;else{lod=(lod+1)%catalog[model_id].lods;load_model();}}
    float ax=s->joyx/128.0f,ay=s->joyy/128.0f;if(fabsf(ax)<.15f)ax=0;if(fabsf(ay)<.15f)ay=0;
    if(walk_mode){yaw+=ax*dt*1.8f;V step=vec(sinf(yaw)*(-ay)*dt*3.0f,0,cosf(yaw)*(-ay)*dt*3.0f);
        step=add(step,vec(cosf(yaw)*(s->rtrig-s->ltrig)/255.0f*dt*2,0,-sinf(yaw)*(s->rtrig-s->ltrig)/255.0f*dt*2));
        move_camera(step);
    }else{turn+=ax*dt*1.4f;zoom=clamp(zoom+ay*dt*2.0f+(s->ltrig-s->rtrig)/255.0f*dt*2.5f,2.3f,10.0f);}
    if(s->buttons&CONT_DPAD_LEFT)light_angle-=dt*1.7f;if(s->buttons&CONT_DPAD_RIGHT)light_angle+=dt*1.7f;
    if(walk_mode){if(s->buttons&CONT_DPAD_UP)pitch=clamp(pitch+dt,-1.0f,1.0f);if(s->buttons&CONT_DPAD_DOWN)pitch=clamp(pitch-dt,-1.0f,1.0f);}
    else{if(s->ltrig>100&&s->rtrig>100){if(s->buttons&CONT_DPAD_UP)inspect_height=clamp(inspect_height+dt*2,.5f,4.5f);if(s->buttons&CONT_DPAD_DOWN)inspect_height=clamp(inspect_height-dt*2,.5f,4.5f);}
        else{if(s->buttons&CONT_DPAD_UP)light_y=clamp(light_y+dt*2,.3f,5);if(s->buttons&CONT_DPAD_DOWN)light_y=clamp(light_y-dt*2,.3f,5);}}
}
static void __attribute__((unused)) controls(void){maple_device_t *d=maple_enum_type(0,MAPLE_FUNC_CONTROLLER);cont_state_t *s=d?maple_dev_status(d):NULL;if(s)process_controls(s);}
static void init(void){
    vid_set_mode(DM_640x480,PM_RGB565);
    pvr_init_params_t params={.opb_sizes={PVR_BINSIZE_32,0,PVR_BINSIZE_32,0,PVR_BINSIZE_16},.vertex_buf_size=1536*1024,.autosort_disabled=1,.opb_overflow_count=3};
    pvr_init(&params);pvr_set_bg_color(.012f,.019f,.026f);
    build_torch_cookie();
    draws=malloc(MAX_TRI*sizeof(DT));if(!draws){fail("Draw cache allocation failed");exit(1);}
    tex[0].c=load_txr("/cd/wall.rgb",256*256*2);tex[0].n=load_txr("/cd/wall.sr",256*256*2);tex[0].s=load_txr("/cd/metal.env",128*128*2);tex[0].size=256;make_headers(&tex[0],128);
    tex[2].c=load_txr("/cd/gun.rgb",64*64*2);tex[2].n=load_txr("/cd/gun.sr",64*64*2);tex[2].s=tex[0].s;tex[2].size=64;make_headers(&tex[2],128);
    fontmem=load_txr("/cd/font.rgb",256*256*2);pvr_poly_cxt_t c;
    glowmem=load_txr("/cd/glow.argb",64*64*2);
    pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_ARGB4444|PVR_TXRFMT_TWIDDLED,64,64,glowmem,PVR_FILTER_BILINEAR);
    c.gen.culling=PVR_CULLING_NONE;c.depth.write=PVR_DEPTHWRITE_DISABLE;c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.blend.src=PVR_BLEND_SRCALPHA;c.blend.dst=PVR_BLEND_ONE;pvr_poly_compile(&glow_hdr,&c);
    pvr_poly_cxt_col(&c,PVR_LIST_TR_POLY);c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_ALWAYS;c.depth.write=PVR_DEPTHWRITE_DISABLE;pvr_poly_compile(&ui_hdr,&c);
    pvr_poly_cxt_col(&c,PVR_LIST_TR_POLY);c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_GEQUAL;c.depth.write=PVR_DEPTHWRITE_DISABLE;pvr_poly_compile(&flat,&c);
    pvr_poly_cxt_txr(&c,PVR_LIST_TR_POLY,PVR_TXRFMT_ARGB1555|PVR_TXRFMT_TWIDDLED,256,256,fontmem,PVR_FILTER_NONE);
    c.gen.culling=PVR_CULLING_NONE;c.depth.comparison=PVR_DEPTHCMP_ALWAYS;c.depth.write=PVR_DEPTHWRITE_DISABLE;c.txr.env=PVR_TXRENV_MODULATEALPHA;pvr_poly_compile(&font_hdr,&c);
    FILE *f=fopen("/cd/models.txt","r");if(!f){fail("Model catalog missing");return;}fscanf(f,"%d\n",&model_count);model_count=(int)clamp(model_count,1,MAX_MODELS);
    for(int i=0;i<model_count;i++)fscanf(f,"%23s %d %79[^\n]\n",catalog[i].dir,&catalog[i].lods,catalog[i].name);fclose(f);
    gallery_model=model_count>2?2:0;
#if defined(S9_AUTOTEST) || defined(S9_TOURTEST)
    encounter_on=0;model_id=gallery_model;load_model();
#elif defined(S9_ENCOUNTERTEST)
    room_id=1;encounter_start(1);
#else
    encounter_reset();encounter_on=walk_mode=1;
#endif
    world_initialize();
    telemetry.models=model_count;telemetry.magic=0x53394443;telemetry.ready=1;
    telemetry.texture_bytes=512*512*4+256*256*2+256*256*4+256*256*2+64*64*2+128*128*2+64*64*4;
    last_time=fps_time=timer_us_gettime64();
}
int main(void){
    init();for(;;){uint64_t now=timer_us_gettime64();dt=clamp((now-last_time)/1000000.0f,.001f,.08f);last_time=now;
#if !defined(S9_AUTOTEST) && !defined(S9_TOURTEST) && !defined(S9_ENCOUNTERTEST) && !defined(S9_WORLDTEST)
        controls();
#endif
#ifdef S9_ENCOUNTERTEST
        encounter_test_control(telemetry.frame);
#endif
#ifdef S9_WORLDTEST
        world_test_control(telemetry.frame);
#endif
        if(encounter_on&&!pause_mode)encounter_update();
#ifdef S9_AUTOTEST
        uint32_t f=telemetry.frame;
        turn=0;zoom=6.3f;walk_mode=0;extra_on=0;light_angle=-.7f;light_y=3.4f;
        if(f>=16&&f<32)bump_on=0;else bump_on=1;
        if(f>=32)light_angle=1.2f;if(f>=48)wire_on=1;
        if(f==12)capture(0);if(f==28)capture(1);if(f==44)capture(2);if(f==60)capture(3);
        telemetry.stage=f/16;
#endif
#ifdef S9_TOURTEST
        uint32_t phase=telemetry.frame/8;
        if(phase<(uint32_t)model_count*3+2){
            if(telemetry.frame%8==0){int m=phase/3,l=phase%3;
                if(phase>=(uint32_t)model_count*3){m=phase==(uint32_t)model_count*3+1&&model_count>1?1:0;l=0;}if(l>=catalog[m].lods)l=catalog[m].lods-1;
                if(m!=model_id||l!=lod){model_id=m;lod=l;load_model();}dc_capture_sizes[0]=0;}
            bump_on=1;extra_on=0;wire_on=0;turn=.27f;zoom=5.5f;walk_mode=0;
            if(phase==(uint32_t)model_count*3){walk_mode=1;yaw=0;pitch=0;
                if(telemetry.frame%8==0){camera=vec(0,1.8f,1.4f);move_camera(vec(0,0,.4f));if(camera.z<1.65f)telemetry.system_checks|=1;
                    camera=vec(-2.8f,1.8f,10.2f);move_camera(vec(0,0,.6f));if(camera.z<10.3f)telemetry.system_checks|=2;
                    camera=vec(0,1.8f,10.2f);move_camera(vec(0,0,.6f));if(camera.z>10.3f)telemetry.system_checks|=4;
                    camera=vec(3.4f,1.8f,0);move_camera(vec(10,0,0));if(camera.x==3.5f)telemetry.system_checks|=8;camera=vec(0,1.8f,8);}
                move_camera(vec(0,0,.8f));if(camera.z>12)telemetry.system_checks|=16;
            }
            if(phase==(uint32_t)model_count*3+1){extra_on=1;zoom=2.8f;turn=.3f;inspect_height=3.0f;}
            if(telemetry.frame%8==6){telemetry.capture_sequence=0;capture(0);capture_telemetry=telemetry;capture_telemetry.capture_sequence=phase+1;telemetry.capture_sequence=phase+1;}
        }
        telemetry.stage=phase;
#endif
        pulse=.5f+.5f*sinf(now/700000.0f);update_camera();ndraw=tri_count=0;environment();if(encounter_on){encounter_draw();encounter_weapon();}else imported_model();
        uint64_t built=timer_us_gettime64();pvr_wait_ready();uint64_t waited=timer_us_gettime64();telemetry.submitted_triangles=0;pvr_scene_begin();pvr_list_begin(PVR_LIST_OP_POLY);draw_geometry(0);pvr_list_finish();
        pvr_list_begin(PVR_LIST_PT_POLY);draw_geometry(3);pvr_list_finish();
        pvr_list_begin(PVR_LIST_TR_POLY);if(bump_on)draw_geometry(1);draw_flashlight_cookie();if(extra_on)draw_geometry(2);
        if(wire_on){pvr_prim(&flat,sizeof(flat));for(int i=0;i<ndraw;i++)if(draws[i].mat==1){line(draws[i].v[0],draws[i].v[1]);line(draws[i].v[1],draws[i].v[2]);line(draws[i].v[2],draws[i].v[0]);}}
        lamps();uint64_t submitted=timer_us_gettime64();hud();if(pause_mode)menu_draw();uint64_t uied=timer_us_gettime64();pvr_list_finish();pvr_scene_finish();telemetry.frame++;fps_frames++;
        uint64_t end=timer_us_gettime64();if(!telemetry.fps100&&end>now)telemetry.fps100=100000000/(end-now);
        if(end-fps_time>=1000000){telemetry.fps100=(uint64_t)fps_frames*100000000/(end-fps_time);fps_time=end;fps_frames=0;}
        telemetry.source_triangles=tri_count;telemetry.visible_triangles=ndraw;telemetry.passes=1+bump_on+extra_on;
        telemetry.bump=bump_on;telemetry.extra=extra_on;telemetry.wire=wire_on;telemetry.camera_x=camera.x;telemetry.camera_z=camera.z;telemetry.light_x=light.x;telemetry.light_z=light.z;
        world_tick_stats();telemetry.render_us=end-now;telemetry.texture_bytes=texture_allocation();telemetry.free_vram=pvr_mem_available();telemetry.geometry_us=built-now;telemetry.gpu_wait_us=waited-built;telemetry.submit_us=submitted-waited;telemetry.ui_us=uied-submitted;
    }
}
