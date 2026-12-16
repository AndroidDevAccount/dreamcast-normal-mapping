/* Door-loaded areas retain the original facility and add the supplied rooms. */
#include "music.h"
typedef struct {uint32_t magic,room,loads,transitions,npc_draws,talks,weapon_switches,ready,music_fills,music_errors,music_playing,gallery_entries,source_props,source_room,source_npcs,checks;float length,height,camera_x,camera_z;} WorldStats;
volatile WorldStats world_stats;
static MeshSlot room_mesh,weapon_mesh,torch_mesh,npc_mesh[3];
#include "room_clusters.h"
static float corridor_length=46.5f,corridor_height=5.14f;
static V gallery_return_camera;static float gallery_return_yaw,gallery_return_pitch;static Fixture gallery_return_lights[4];
static V npc_positions[3];static float npc_scale[3];static int npc_material[3]={4,5,10};static int npc_count,room_before_gallery,dialog_actor,dialog_line;
static V npc_home[3];static int npc_rig[3];static volatile uint32_t knight_draws;
#define WORLD_ROOM_COUNT 6
static Enemy room_enemies[WORLD_ROOM_COUNT][2];static int enemy_room_ready[WORLD_ROOM_COUNT];
static int saved_lights[WORLD_ROOM_COUNT][4],light_room_ready[WORLD_ROOM_COUNT];
static float dialog_time;static const char *room_names[WORLD_ROOM_COUNT]={
    "01 SECTOR 9 ENTRY CORRIDOR",
    "02 SCI-FI TRANSIT JUNCTION",
    "03 REACTOR ACCESS CORRIDOR",
    "04 CONTAINMENT BREACH HALL",
    "05 SUB-LEVEL SERVICE TUNNEL",
    "06 ANCIENT EXCAVATION DUNGEON"
};
static const char *weapon_paths[]={"handgun","flamethrower","sword"};
static const char *weapon_names[]={"HANDGUN","FLAMETHROWER","SLOTH SWORD"};
static const char *dialog[3][3]={
    {"THE POWER GRID IS BARELY HOLDING.","FOLLOW THE HALL. EMILY KNOWS THE OLD DOOR.","KEEP YOUR LIGHT CLOSE."},
    {"THE RUINS PREDATE THIS FACILITY.","THE GREEN KEEPER REMEMBERS WHY.","THERE IS MORE HERE THAN METAL AND STONE."},
    {"YOU ARE LOUD FOR A CREATURE OF QUESTIONS.","STEEL RECALLS THE FORGE. STONE THE MOUNTAIN.","WHEN LIGHTS FAIL, LISTEN BEFORE YOU MOVE."}
};
static void world_tick_stats(void){
    world_stats.magic=0x53395743;world_stats.room=room_id;world_stats.ready=1;world_stats.music_fills=music_fills;world_stats.music_errors=music_errors;world_stats.music_playing=music_playing;
    world_stats.source_props=weapon_mesh.m.nf+(flashlight?torch_mesh.m.nf:0);world_stats.source_room=room_mesh.m.nf;world_stats.source_npcs=0;for(int i=0;i<npc_count;i++)world_stats.source_npcs+=npc_mesh[i].m.nf;
    world_stats.length=room_length;world_stats.height=room_height;world_stats.camera_x=camera.x;world_stats.camera_z=camera.z;
}
static void load_weapon(void){pvr_wait_ready();char base[128],meshpath[160];snprintf(base,sizeof(base),"/cd/props/%s",weapon_paths[weapon_kind]);snprintf(meshpath,sizeof(meshpath),"%s/mesh.bin",base);load_mesh_slot(&weapon_mesh,meshpath);load_material(2,base,256,256,1,128);}
static void load_torch(void){load_mesh_slot(&torch_mesh,"/cd/props/flashlight/mesh.bin");load_material(6,"/cd/props/flashlight",128,128,1,128);}
static void release_world_assets(void){
    room_clip_release();
    destroy_mesh_slot(&room_mesh);free_material(3);
    for(int i=0;i<3;i++){destroy_mesh_slot(&npc_mesh[i]);free_material(npc_material[i]);}npc_count=0;
}
static void loading_screen(const char *name){
    pvr_wait_ready();pvr_scene_begin();pvr_list_begin(PVR_LIST_OP_POLY);pvr_list_finish();pvr_list_begin(PVR_LIST_TR_POLY);
    rect(&ui_hdr,0,0,640,480,0xff080e14,1,0,0,0,0);text(42,195,"OPENING DOOR / LOADING AREA",0xff9bdecc);text(42,226,name,0xffc3d1dd);pvr_list_finish();pvr_scene_finish();pvr_wait_ready();
}
static void load_npc(int slot,const char *name,V position){char base[128],path[160];snprintf(base,sizeof(base),"/cd/npc/%s",name);snprintf(path,sizeof(path),"%s/mesh.bin",base);load_mesh_slot(&npc_mesh[slot],path);int is_sage=strcmp(name,"sage")==0;int color=is_sage?128:256,normal=is_sage?128:256;load_material(npc_material[slot],base,color,normal,0,128);npc_positions[slot]=npc_home[slot]=position;npc_rig[slot]=strcmp(name,"sun")==0?1:strcmp(name,"hollow")==0?2:0;npc_scale[slot]=strcmp(name,"sun")==0?.95f:.62f;if(strcmp(name,"hollow")==0)npc_mesh[slot].m.flags|=2;npc_count=slot+1;}
static void world_load(int next,int from_end){
    if(next<0)next=0;if(next>=WORLD_ROOM_COUNT)next=WORLD_ROOM_COUNT-1;
    if(encounter_on){for(int i=0;i<4;i++)saved_lights[room_id][i]=fixtures[i].on;light_room_ready[room_id]=1;
        if(room_id!=1){memcpy(room_enemies[room_id],game_state.enemy,sizeof(game_state.enemy));enemy_room_ready[room_id]=1;}}
    loading_screen(room_names[next]);release_world_assets();dialog_time=0;world_stats.loads++;if(next!=room_id)world_stats.transitions++;room_id=next;encounter_on=walk_mode=1;
    if(room_is_industrial(room_id)){room_length=28;room_height=4.8f;encounter_start(0);world_stats.checks|=4;}
    else{
        unload_model();animation_active=0;free(animation_data);animation_data=NULL;animation_poses=NULL;
        int is_corridor=(room_id==1||room_id==3);
        room_length=is_corridor?corridor_length:28;room_height=is_corridor?corridor_height:5.18f;
        const char *base=is_corridor?"/cd/rooms/corridor":"/cd/rooms/dungeon";char path[128];snprintf(path,sizeof(path),"%s/mesh.bin",base);load_mesh_slot(&room_mesh,path);load_material(3,base,is_corridor?512:256,256,is_corridor,0);
        if(room_id==1){load_npc(0,"daven",vec(-1.7f,0,7));load_npc(1,"emily",vec(1.6f,0,room_length-13));world_stats.checks|=1;}
        else if(room_id==3){encounter_start(0);world_stats.checks|=1;}
        else{load_npc(0,"sun",vec(-2.3f,0,5));load_npc(1,"hollow",vec(2.3f,0,11));load_npc(2,"sage",vec(-2.1f,0,19));encounter_start(0);world_stats.checks|=2;}
    }
    if(room_id!=1){
        if(enemy_room_ready[room_id])memcpy(game_state.enemy,room_enemies[room_id],sizeof(game_state.enemy));
        else if(room_id==5){game_state.enemy[0]=(Enemy){.p={1.4f,0,16},.heading=PI,.hp=3};game_state.enemy[1]=(Enemy){.hp=0,.dead=10};enemy_room_ready[room_id]=1;}
        else if(room_id==3){game_state.enemy[0]=(Enemy){.p={-1.4f,0,12},.heading=PI,.hp=3};game_state.enemy[1]=(Enemy){.p={1.5f,0,25},.heading=PI,.time=.5f,.hp=3};enemy_room_ready[room_id]=1;}
        else if(room_id==2||room_id==4){game_state.enemy[0]=(Enemy){.p={1.4f,0,5.5f},.heading=PI,.hp=3};game_state.enemy[1]=(Enemy){.p={-1.5f,0,14.5f},.heading=PI,.time=.7f,.hp=3};enemy_room_ready[room_id]=1;}
    }
    for(int i=0;i<4;i++){
        int def_on=(room_id==4)?(i==0||i==2):(room_id==2)?(i!=1):1;
        fixtures[i].on=light_room_ready[room_id]?saved_lights[room_id][i]:def_on;
        fixtures[i].broken_time=0;
        fixtures[i].p=vec(i&1?1.6f:-1.6f,room_height-.38f,room_is_industrial(room_id)?1+i*6:-2+room_length*(i+.5f)/4);
    }
    static_environment_ready=0;
    camera=vec(0,1.7f,from_end?room_length-7.5f:-2.8f);yaw=from_end?PI:0;pitch=0;door_cooldown=1.2f;game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;
    if(!weapon_mesh.m.v)load_weapon();if(!torch_mesh.m.v)load_torch();last_time=timer_us_gettime64();world_tick_stats();
}
static void world_initialize(void){
    FILE *f=fopen("/cd/rooms/meta.txt","r");if(f){fscanf(f,"%f %f",&corridor_length,&corridor_height);fclose(f);}
    music_init();if(encounter_on){load_weapon();load_torch();}world_tick_stats();
}
static void world_environment(void){V offset=vec(0,room_id==5?-.18f:0,room_length*.5f-5);float scale=room_height/3;room_clip_select(offset,scale);render_slot(&room_mesh,3,offset,PI,scale,1);render_face_subset=NULL;render_project_mark=NULL;render_subset_count=0;env_tris=tri_count;}
static void world_characters(void){
    for(int i=0;i<npc_count;i++){V p=npc_positions[i];if(dot(sub(p,camera),sub(p,camera))>15*15)continue;
        float angle=PI;if(room_id==1)angle=fast_angle(camera.x-p.x,camera.z-p.z);
        if(npc_rig[i]){set_procedural_walk(npc_rig[i],game_state.clock*4.8f+i*PI);angle=cosf(game_state.clock*.4f+i*PI)>=0?0:PI;knight_draws++;}
        render_slot(&npc_mesh[i],npc_material[i],p,angle,npc_scale[i],0);procedural_walk=0;world_stats.npc_draws++;}
}
static int near_npc(void){int best=-1;float closest=3.5f*3.5f;for(int i=0;i<npc_count;i++){V d=sub(npc_positions[i],camera);d.y=0;float dd=dot(d,d);if(dd<closest&&dot(norm(d),forward)>.25f){closest=dd;best=i;}}return best;}
static void world_interact(void){
    if(camera.z>room_length-8&&room_id<WORLD_ROOM_COUNT-1){world_load(room_id+1,0);return;}
    if(camera.z< -2.0f&&room_id>0){world_load(room_id-1,1);return;}
    int actor=near_npc();if(actor>=0){if(room_id==5&&actor<2)return;dialog_actor=room_id==5?2:actor;dialog_line=world_stats.talks%3;dialog_time=6;world_stats.talks++;if(room_id==5)world_stats.checks|=8;}
}
static void world_cycle_weapon(void){weapon_kind=(weapon_kind+1)%3;load_weapon();world_stats.weapon_switches++;if(world_stats.weapon_switches>=2)world_stats.checks|=16;}
static void world_update(void){
    if(room_id==5)for(int i=0;i<npc_count;i++)if(npc_rig[i])npc_positions[i]=add(npc_home[i],vec(0,0,sinf(game_state.clock*.4f+i*PI)*1.7f));
    dialog_time=fmaxf(0,dialog_time-dt);game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;
    encounter_stats.alive=0;encounter_stats.player_hp=game_state.hp;encounter_stats.ammo=game_state.ammo;encounter_stats.broken_lights=4-__builtin_popcount(live_lights());
}
static void world_move(V step){
    V next=add(camera,step);next.x=clamp(next.x,-3.35f,3.35f);next.z=clamp(next.z,-4.3f,room_length-6);
    for(int i=0;i<npc_count;i++){V d=sub(next,npc_positions[i]);if(d.x*d.x+d.z*d.z<.55f*.55f)return;}camera=next;
    if(door_cooldown<=0&&fabsf(camera.x)<1.8f){
        if(camera.z>room_length-6.6f&&room_id<WORLD_ROOM_COUNT-1){world_load(room_id+1,0);return;}
        if(camera.z<-3.9f&&room_id>0){world_load(room_id-1,1);return;}
    }
}
static void world_gallery(int entering){
    pvr_wait_ready();
    if(entering){gallery_return_camera=camera;gallery_return_yaw=yaw;gallery_return_pitch=pitch;memcpy(gallery_return_lights,fixtures,sizeof(fixtures));room_before_gallery=room_id;release_world_assets();destroy_mesh_slot(&weapon_mesh);destroy_mesh_slot(&torch_mesh);free_material(2);free_material(6);world_stats.gallery_entries++;}
    else{world_load(room_before_gallery,0);camera=gallery_return_camera;yaw=gallery_return_yaw;pitch=gallery_return_pitch;memcpy(fixtures,gallery_return_lights,sizeof(fixtures));game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;static_environment_ready=0;}
}
static void world_weapon(void){
    float recoil=gun_flash>0?gun_flash*.5f:0,lower=game_state.reload>0?.15f:0;model_viewmodel=1;
    V position=weapon_kind==2?vec(.28f,-.65f,.9f):vec(.25f,-.45f-lower,.7f-recoil);float scale=weapon_kind==2?.34f:weapon_kind==1?.16f:.13f;
    float swing=weapon_kind==2?sinf(clamp(game_state.cooldown/.5f,0,1)*PI):0;position.x-=swing*.5f;
    render_slot(&weapon_mesh,2,position,PI+swing*.7f,scale,1);
    if(flashlight)render_slot(&torch_mesh,6,vec(-.32f,-.3f,.55f),PI,.04f,1);model_viewmodel=0;
}
static void world_hint(void){
    if(dialog_time>0){rect(&ui_hdr,28,296,584,68,0xee08141c,12,0,0,0,0);text(40,303,dialog_actor==2?"THE GREEN KEEPER":dialog_actor==1?"EMILY":"DAVEN",0xff9bdecc);text(40,329,dialog[dialog_actor][dialog_line],0xffe0e6df);}
    char hbuf[96];const char *hint="START PAUSE/MAP  DPAD LEFT WEAPON";
    if(camera.z>room_length-10.5f&&room_id<WORLD_ROOM_COUNT-1){snprintf(hbuf,sizeof(hbuf),"AIRLOCK -> %s",room_names[room_id+1]);hint=hbuf;}
    else if(camera.z<-1.5f&&room_id>0){snprintf(hbuf,sizeof(hbuf),"RETURN -> %s",room_names[room_id-1]);hint=hbuf;}
    else if(near_npc()>=0){hint="DPAD UP / E: TALK";}
    text(38,365,hint,0xffd0d8c6);
}
static void world_hud(void){
    /* Pulled inside NTSC 480i CRT safe-title bounds (x=28..612, y=28..444). */
    rect(&ui_hdr,28,28,584,64,0xc50a1119,9,0,0,0,0);rect(&ui_hdr,28,386,584,56,0xc50a1119,9,0,0,0,0);char b[160];
    text(38,33,room_names[room_id],0xff9bdecc);snprintf(b,sizeof(b),"HP %d  AMMO %d/12  %s",game_state.hp,game_state.ammo,weapon_names[weapon_kind]);text(38,52,b,0xffdce4ea);
    snprintf(b,sizeof(b),"%2.1f FPS  %lu TRI  %s  %.2f MB",telemetry.fps100/100.0,(unsigned long)telemetry.visible_triangles,bump_on?"BUMP ON":"GOURAUD",telemetry.texture_bytes/1048576.0);text(38,71,b,0xff98a8b3);
    text(38,392,"Y/A MOVE  X/B STRAFE  STICK LOOK (INV)",0xffb9d3d9);text(38,414,"R FIRE  L LIGHT  DPAD UP USE / DN RELOAD",0xff8eabb5);
    uint32_t reticle=hit_confirm_time>0?0xffffac65:0xff94d8cb;
    rect(&ui_hdr,315,239,10,2,reticle,10,0,0,0,0);rect(&ui_hdr,319,235,2,10,reticle,10,0,0,0,0);
    if(hit_confirm_time>0){text(306,269,"HIT",0xffffbc76);for(int i=0;i<4;i++)rect(&ui_hdr,310+(i&1?16:0),230+(i&2?16:0),4,4,reticle,10,0,0,0,0);}world_hint();
    if(game_state.reload>0)text(260,290,"RELOADING",0xffc5d8df);
    if(game_state.hp<=0)text(80,190,"YOU DIED - START / RESTART ENCOUNTER",0xffff8a73);
}
#ifdef S9_WORLDTEST
static void world_test_capture(int n){telemetry.capture_sequence=0;capture(0);capture_telemetry=telemetry;capture_telemetry.capture_sequence=n;telemetry.capture_sequence=n;}
static void world_test_control(uint32_t f){
    encounter_freeze=1;
    if(f==12)world_test_capture(1);
    if(f==20){camera.z=22;world_interact();camera=vec(-1.7f,1.7f,2);}
    if(f==32)world_test_capture(2);
    if(f==44){camera=vec(1.6f,1.7f,room_length-19);yaw=0;}
    if(f==58)world_test_capture(3);
    if(f==70){world_load(5,0);camera=vec(0,1.7f,4.5f);}
    if(f==82)world_test_capture(4);
    if(f==90){camera=vec(-1.5f,1.7f,16.5f);yaw=0;world_interact();}
    if(f==98)world_test_capture(5);
    if(f==110)world_cycle_weapon();if(f==122)world_test_capture(6);
    if(f==130)world_cycle_weapon();if(f==142)world_test_capture(7);
    if(f==150){world_gallery(1);encounter_on=walk_mode=0;model_id=7;lod=1;load_model();turn=0;zoom=4.8f;}
    if(f==164)world_test_capture(8);
    if(f==174){model_id=8;lod=1;load_model();}if(f==188)world_test_capture(9);
    if(f==198){model_id=9;lod=2;load_model();}if(f==212)world_test_capture(10);
    if(f==224){model_id=6;lod=0;load_model();}if(f==238)world_test_capture(11);
    if(f==250)world_gallery(0);if(f==260){world_load(0,0);}
}
#endif
