/* Door-loaded areas retain the original facility and add the supplied rooms. */
#include "music.h"
typedef struct {uint32_t magic,room,loads,transitions,npc_draws,talks,weapon_switches,ready,music_fills,music_errors,music_playing,gallery_entries,source_props,source_room,source_npcs,checks;float length,height,camera_x,camera_z;} WorldStats;
volatile WorldStats world_stats;
static MeshSlot room_mesh,weapon_mesh,torch_mesh,npc_mesh[4];
#include "room_clusters.h"
static float corridor_length=28.0f,corridor_height=4.8f;
static V gallery_return_camera;static float gallery_return_yaw,gallery_return_pitch;static Fixture gallery_return_lights[4];
static V npc_positions[4];static float npc_scale[4],npc_radius[4];static int npc_material[4]={4,5,10,11};static int npc_count,room_before_gallery,dialog_actor,dialog_line;
static V npc_home[4];static int npc_rig[4],npc_spin[4];static const char *npc_names[4];static volatile uint32_t knight_draws;
static float daven_anim_t,daven_yaw;static int daven_walking,daven_dir=1;
#define WORLD_ROOM_COUNT 7
static Enemy room_enemies[WORLD_ROOM_COUNT][2];static int enemy_room_ready[WORLD_ROOM_COUNT];
static int saved_lights[WORLD_ROOM_COUNT][4],light_room_ready[WORLD_ROOM_COUNT];
static float dialog_time;static const char *room_names[WORLD_ROOM_COUNT]={
    "00 CENTRAL HUB ROTUNDA",
    "01 ZOMBIE CONTAINMENT BAY",
    "02 CREW TRANSIT BAY",
    "03 CASTLE EXCAVATION DUNGEON",
    "04 VOLCANIC CRYPT",
    "05 MECH & RELIC VAULT",
    "06 ARMORY & SPECIMEN LAB"
};
static const char *spoke_short[6]={
    "SPOKE 1: ZOMBIE BAY",
    "SPOKE 2: DAVEN & EMILY",
    "SPOKE 3: CASTLE DUNGEON",
    "SPOKE 4: VOLCANIC CRYPT",
    "SPOKE 5: MECH & HELMET",
    "SPOKE 6: ARMORY & LAB"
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
    for(int i=0;i<4;i++){destroy_mesh_slot(&npc_mesh[i]);free_material(npc_material[i]);npc_rig[i]=npc_spin[i]=0;npc_names[i]=NULL;}npc_count=0;
}
static void loading_screen(const char *name){
    pvr_wait_ready();pvr_scene_begin();pvr_list_begin(PVR_LIST_OP_POLY);pvr_list_finish();pvr_list_begin(PVR_LIST_TR_POLY);
    rect(&ui_hdr,0,0,640,480,0xff080e14,1,0,0,0,0);text(42,195,"OPENING DOOR / LOADING AREA",0xff9bdecc);text(42,226,name,0xffc3d1dd);pvr_list_finish();pvr_scene_finish();pvr_wait_ready();
}
static void load_npc(int slot,const char *name,const char *label,V position){char base[128],path[160];snprintf(base,sizeof(base),"/cd/npc/%s",name);snprintf(path,sizeof(path),"%s/mesh.bin",base);load_mesh_slot(&npc_mesh[slot],path);int is_sage=strcmp(name,"sage")==0;int is_daven=strcmp(name,"daven")==0;int color=is_daven?512:is_sage?128:256,normal=is_daven?512:is_sage?128:256;load_material(npc_material[slot],base,color,normal,0,is_daven||strcmp(name,"emily")==0?0:128);npc_positions[slot]=npc_home[slot]=position;npc_rig[slot]=strcmp(name,"sun")==0?1:strcmp(name,"hollow")==0?2:0;npc_spin[slot]=0;npc_scale[slot]=strcmp(name,"sun")==0?.95f:.62f;npc_radius[slot]=.68f;npc_names[slot]=label;if(strcmp(name,"hollow")==0)npc_mesh[slot].m.flags|=2;npc_count=slot+1;}
static void load_npc_anim(const char *path,uint32_t expected_nv){
    free(animation_data);animation_data=NULL;animation_poses=NULL;size_t bytes;
    animation_data=load_file(path,&bytes);
    if(animation_data){uint32_t *h=(uint32_t*)animation_data;
        if(bytes<24||memcmp(h,"S9A1",4)||h[1]!=expected_nv||bytes!=24+(size_t)h[1]*(h[2]+h[3])*18){fail("NPC anim mismatch");free(animation_data);animation_data=NULL;}
        else{animation_walk_frames=h[2];animation_attack_frames=h[3];memcpy(&animation_walk_duration,animation_data+16,4);memcpy(&animation_attack_duration,animation_data+20,4);animation_poses=(const int16_t*)(animation_data+24);}}
}
static void load_exhibit(int slot,const char *name,const char *label,V position,float scale,int spin,int double_sided){
    char base[128],path[160];snprintf(base,sizeof(base),"/cd/npc/%s",name);snprintf(path,sizeof(path),"%s/mesh.bin",base);
    load_mesh_slot(&npc_mesh[slot],path);load_material(npc_material[slot],base,256,256,0,0);
    npc_positions[slot]=npc_home[slot]=position;npc_scale[slot]=scale;npc_rig[slot]=0;npc_spin[slot]=spin;npc_names[slot]=label;
    npc_radius[slot]=strcmp(name,"lythos")==0?1.15f:strcmp(name,"gargoyle")==0?1.05f:strcmp(name,"iron")==0?.85f:.68f;
    if(double_sided)npc_mesh[slot].m.flags|=2;
    npc_count=slot+1;
}
static void load_prop_display(int slot,const char *name,const char *label,V position,float scale){
    char base[128],path[160];snprintf(base,sizeof(base),"/cd/props/%s",name);snprintf(path,sizeof(path),"%s/mesh.bin",base);
    load_mesh_slot(&npc_mesh[slot],path);load_material(npc_material[slot],base,256,256,0,0);
    npc_positions[slot]=npc_home[slot]=position;npc_scale[slot]=scale;npc_rig[slot]=0;npc_spin[slot]=1;npc_radius[slot]=.55f;npc_names[slot]=label;
    npc_count=slot+1;
}
static V push_out_actors(V p){
    if(room_has_zombies(room_id)){
        for(int i=0;i<2;i++)if(game_state.enemy[i].hp>0)p=push_out_circle(p,game_state.enemy[i].p,0.78f);
    }
    for(int i=0;i<npc_count;i++){
        float r=npc_radius[i]>0.1f?npc_radius[i]:0.68f;
        p=push_out_circle(p,npc_positions[i],r);
    }
    return p;
}
static int hub_looked_spoke(void){
    if(room_id!=0)return -1;
    int best=-1;float best_s=.84f;
    for(int s=0;s<6;s++){
        float a=s*(PI/3.0f);V target=vec(sinf(a)*8.8f,1.7f,cosf(a)*8.8f);
        V d=sub(target,camera);float dist=fsqrt(fmaxf(dot(d,d),.001f));
        float align=dot(mul(d,1.0f/dist),forward);
        if(dist<3.6f&&align>.55f)return s;
        if(align>best_s){best_s=align;best=s;}
    }
    return best;
}
static void load_stone_wall(void){
    free_material(3);tex[3].size=256;tex[3].normal_size=256;
    tex[3].c=load_txr("/cd/stone.rgb",256*256*2);tex[3].n=load_txr("/cd/stone.sr",256*256*2);tex[3].s=tex[0].s;
    material_reflection[3]=0;make_headers(&tex[3],128);
}
static void world_load(int next,int from_spoke){
    if(next<0)next=0;if(next>=WORLD_ROOM_COUNT)next=0;
    if(encounter_on){for(int i=0;i<4;i++)saved_lights[room_id][i]=fixtures[i].on;light_room_ready[room_id]=1;
        if(room_has_zombies(room_id)){memcpy(room_enemies[room_id],game_state.enemy,sizeof(game_state.enemy));enemy_room_ready[room_id]=1;}}
    loading_screen(room_names[next]);release_world_assets();dialog_time=0;world_stats.loads++;if(next!=room_id)world_stats.transitions++;room_id=next;encounter_on=walk_mode=1;
    room_length=28;room_height=room_id==0?5.2f:4.8f;
    unload_model();animation_active=0;free(animation_data);animation_data=NULL;animation_poses=NULL;
    if(room_id==0){
        /* Circular Central Hub Rotunda */
        world_stats.checks|=4;
    }else if(room_id==1){
        /* Spoke 1: Doom 3 Zombie Containment Bay */
        encounter_start(0);world_stats.checks|=4;
    }else if(room_id==2){
        /* Spoke 2: Crew Transit Bay (Hero 512x512 Animated Daven & 512x512 Emily) */
        load_npc(0,"daven","DAVEN",vec(-1.4f,0,6.0f));load_npc(1,"emily","EMILY",vec(1.5f,0,14.5f));
        load_npc_anim("/cd/npc/daven.anim",npc_mesh[0].m.nv);
        daven_anim_t=0;daven_yaw=PI;daven_walking=1;daven_dir=1;
        world_stats.checks|=1;
    }else if(room_id==3){
        /* Spoke 3: Castle Excavation Dungeon (Sun Knight, Hollowmourn, Green Sage + Zombie) */
        load_stone_wall();
        load_npc(0,"sun","SUN KNIGHT",vec(-2.3f,0,5));load_npc(1,"hollow","HOLLOWMOURN",vec(2.3f,0,11));load_npc(2,"sage","THE GREEN KEEPER",vec(-2.1f,0,18.5f));
        encounter_start(0);world_stats.checks|=2;
    }else if(room_id==4){
        /* Spoke 4: Volcanic Crypt (Gargoyle + Iron Stalker) */
        load_stone_wall();
        load_exhibit(0,"gargoyle","GARGOYLE",vec(0.0f,.55f,9.0f),1.05f,1,0);
        load_exhibit(1,"iron","IRON STALKER",vec(0.0f,0.0f,16.5f),.85f,0,0);
        world_stats.checks|=2;
    }else if(room_id==5){
        /* Spoke 5: Mech & Relic Vault (Damaged Helmet + Lythos Mech) */
        load_exhibit(0,"helmet","DAMAGED HELMET",vec(0.0f,.85f,6.5f),.42f,1,0);
        load_exhibit(1,"lythos","LYTHOS MECH",vec(0.0f,0.0f,15.5f),1.20f,0,0);
        world_stats.checks|=1;
    }else if(room_id==6){
        /* Spoke 6: Armory & Specimen Lab (Classic Flashlight, Sloth Sword, Flamethrower, Zombie-New) */
        load_exhibit(0,"flashlight2","CLASSIC FLASHLIGHT",vec(-2.0f,1.15f,5.5f),.18f,1,0);
        load_prop_display(1,"sword","SLOTH SWORD",vec(1.9f,.45f,8.0f),.55f);
        load_prop_display(2,"flamethrower","FLAMETHROWER",vec(-1.9f,1.05f,11.0f),.32f);
        load_exhibit(3,"zombie2","SPECIMEN: ZOMBIE II",vec(0.4f,0.0f,16.5f),.72f,0,0);
        world_stats.checks|=1;
    }
    if(room_has_zombies(room_id)){
        if(enemy_room_ready[room_id])memcpy(game_state.enemy,room_enemies[room_id],sizeof(game_state.enemy));
        else if(room_id==3){game_state.enemy[0]=(Enemy){.p={1.4f,0,15},.heading=PI,.hp=3};game_state.enemy[1]=(Enemy){.hp=0,.dead=10};enemy_room_ready[room_id]=1;}
        else{game_state.enemy[0]=(Enemy){.p={-1.5f,0,4},.heading=PI,.hp=3};game_state.enemy[1]=(Enemy){.p={1.6f,0,8.5f},.heading=PI,.time=.6f,.hp=3};enemy_room_ready[room_id]=1;}
    }
    for(int i=0;i<4;i++){
        fixtures[i].on=light_room_ready[room_id]?saved_lights[room_id][i]:1;
        fixtures[i].broken_time=0;
        if(room_id==0){
            float a=(i+.5f)*(PI*.5f);
            fixtures[i].p=vec(sinf(a)*4.6f,4.82f,cosf(a)*4.6f);
        }else{
            fixtures[i].p=vec(i&1?1.6f:-1.6f,room_height-.38f,1+i*6);
        }
    }
    static_environment_ready=0;
    if(room_id==0){
        if(from_spoke>=1&&from_spoke<=6){
            float a=(from_spoke-1)*(PI/3.0f);
            camera=vec(sinf(a)*5.8f,1.7f,cosf(a)*5.8f);yaw=a+PI;
        }else{
            camera=vec(0,1.7f,-4.2f);yaw=0;
        }
    }else{
        camera=vec(0,1.7f,-2.5f);yaw=0;
    }
    pitch=0;smooth_ax=smooth_ay=0;door_cooldown=1.2f;game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;
    if(!weapon_mesh.m.v)load_weapon();if(!torch_mesh.m.v)load_torch();last_time=timer_us_gettime64();world_tick_stats();
}
static void world_initialize(void){
    FILE *f=fopen("/cd/rooms/meta.txt","r");if(f){fscanf(f,"%f %f",&corridor_length,&corridor_height);fclose(f);}
    music_init();
    if(encounter_on){
        load_weapon();load_torch();
#if !defined(S9_ENCOUNTERTEST)
        world_load(0,0);
#endif
    }
    world_tick_stats();
}
static void world_environment(void){V offset=vec(0,room_id==3?-.18f:0,room_length*.5f-5);float scale=room_height/3;room_clip_select(offset,scale);render_slot(&room_mesh,3,offset,PI,scale,1);render_face_subset=NULL;render_project_mark=NULL;render_subset_count=0;env_tris=tri_count;}
static void set_daven_pose(void){
    if(!animation_poses)return;
    active_fall=0;fall_s=0;fall_c=1;
    if(daven_walking){
        float f=daven_anim_t/fmaxf(.2f,animation_walk_duration)*animation_walk_frames;
        while(f>=animation_walk_frames)f-=animation_walk_frames;
        int i=(int)f;active_pose0=i;active_pose1=(i+1)%animation_walk_frames;active_pose_mix=f-i;
    }else{
        float f=daven_anim_t/fmaxf(.2f,animation_attack_duration)*animation_attack_frames;
        while(f>=animation_attack_frames)f-=animation_attack_frames;
        int i=(int)f;active_pose0=animation_walk_frames+i;active_pose1=animation_walk_frames+((i+1)%animation_attack_frames);active_pose_mix=f-i;
    }
    pose_pos_t=active_pose_mix*(1.0f/4096.0f);pose_pos_u=(1.0f-active_pose_mix)*(1.0f/4096.0f);
    pose_nrm_t=active_pose_mix*(1.0f/32767.0f);pose_nrm_u=(1.0f-active_pose_mix)*(1.0f/32767.0f);
}
static void world_characters(void){
    for(int i=0;i<npc_count;i++){V p=npc_positions[i];if(dot(sub(p,camera),sub(p,camera))>20*20)continue;
        float angle=PI;
        if(room_id==2&&i==0){
            set_daven_pose();
            render_slot_anim(&npc_mesh[0],npc_material[0],p,daven_yaw,npc_scale[0],animation_poses!=NULL);
            world_stats.npc_draws++;continue;
        }
        if(room_id==2){
            angle=fast_angle(camera.x-p.x,camera.z-p.z);
            p.y+=sinf(game_state.clock*2.1f)*.014f;
        }else if(npc_spin[i])angle=PI+game_state.clock*.55f;
        if(npc_rig[i]){set_procedural_walk(npc_rig[i],game_state.clock*4.8f+i*PI);angle=cosf(game_state.clock*.4f+i*PI)>=0?0:PI;knight_draws++;}
        render_slot(&npc_mesh[i],npc_material[i],p,angle,npc_scale[i],0);procedural_walk=0;world_stats.npc_draws++;}
}
static int near_npc(void){int best=-1;float closest=4.2f*4.2f;for(int i=0;i<npc_count;i++){V d=sub(npc_positions[i],camera);d.y=0;float dd=dot(d,d);if(dd<closest&&dot(norm(d),forward)>.25f){closest=dd;best=i;}}return best;}
static void world_interact(void){
    if(room_id==0){
        int sp=hub_looked_spoke();
        if(sp>=0){world_load(sp+1,0);return;}
        return;
    }
    if(camera.z<-1.5f){world_load(0,room_id);return;}
    int actor=near_npc();
    if(actor>=0){
        if(room_id==2){dialog_actor=actor;dialog_line=world_stats.talks%3;dialog_time=6;world_stats.talks++;}
        else if(room_id==3&&actor==2){dialog_actor=2;dialog_line=world_stats.talks%3;dialog_time=6;world_stats.talks++;world_stats.checks|=8;}
    }
}
static void world_cycle_weapon(void){weapon_kind=(weapon_kind+1)%3;load_weapon();world_stats.weapon_switches++;if(world_stats.weapon_switches>=2)world_stats.checks|=16;}
static void world_update(void){
    if(room_id==2&&npc_count>0){
        /* Daven patrols smoothly along his bay; when player walks close (<3.2m), he stops, turns to face you, and breathes/looks around! */
        V d=sub(camera,npc_positions[0]);float d2=d.x*d.x+d.z*d.z;
        daven_anim_t+=dt;
        if(d2<3.2f*3.2f){
            daven_walking=0;
            float target_yaw=fast_angle(d.x,d.z);
            float diff=target_yaw-daven_yaw;while(diff>PI)diff-=2*PI;while(diff<-PI)diff+=2*PI;
            daven_yaw+=diff*clamp(dt*4.5f,0,1);
        }else{
            daven_walking=1;
            npc_positions[0].z+=daven_dir*dt*.85f;
            if(npc_positions[0].z>9.2f){npc_positions[0].z=9.2f;daven_dir=-1;}
            if(npc_positions[0].z<3.8f){npc_positions[0].z=3.8f;daven_dir=1;}
            float target_yaw=daven_dir>0?0.0f:PI;
            float diff=target_yaw-daven_yaw;while(diff>PI)diff-=2*PI;while(diff<-PI)diff+=2*PI;
            daven_yaw+=diff*clamp(dt*5.0f,0,1);
        }
    }
    if(room_id==3)for(int i=0;i<npc_count;i++)if(npc_rig[i])npc_positions[i]=add(npc_home[i],vec(0,0,sinf(game_state.clock*.4f+i*PI)*1.7f));
    dialog_time=fmaxf(0,dialog_time-dt);game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;
    encounter_stats.alive=0;encounter_stats.player_hp=game_state.hp;encounter_stats.ammo=game_state.ammo;encounter_stats.broken_lights=4-__builtin_popcount(live_lights());
}
static void __attribute__((unused)) world_move(V step){move_camera(step);}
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
    char hbuf[96];const char *hint="WALK INTO ANY GLOWING SPOKE  |  START MAP";
    if(room_id==0){
        int sp=hub_looked_spoke();
        if(sp>=0){snprintf(hbuf,sizeof(hbuf),"%s  (WALK IN OR E)",spoke_short[sp]);hint=hbuf;}
    }else{
        hint="RETURN PORTAL BEHIND YOU  |  START MAP";
        int a=near_npc();
        if(camera.z<-1.2f){hint="RETURN -> 00 CENTRAL HUB ROTUNDA (WALK / E)";}
        else if(a>=0&&npc_names[a]){
            if(room_id==2||(room_id==3&&a==2))snprintf(hbuf,sizeof(hbuf),"%s  -  DPAD UP / E: TALK",npc_names[a]);
            else snprintf(hbuf,sizeof(hbuf),"EXHIBIT: %s",npc_names[a]);
            hint=hbuf;
        }
    }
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
    if(f==12)world_test_capture(1); /* Circular Hub Rotunda */
    if(f==20){world_load(2,0);camera=vec(-1.4f,1.62f,4.55f);yaw=0;}
    if(f==32)world_test_capture(2); /* Spoke 2: Close-up of Hero Daven's Face! */
    if(f==44){world_load(3,0);camera=vec(0,1.7f,4.5f);yaw=0;}
    if(f==58)world_test_capture(3); /* Spoke 3: Castle Dungeon (Knights) */
    if(f==70){camera=vec(-1.5f,1.7f,16.5f);yaw=0;world_interact();}
    if(f==82)world_test_capture(4); /* Spoke 3: Green Keeper Talk */
    if(f==94){world_load(4,0);camera=vec(0,1.7f,4.5f);yaw=0;}
    if(f==108)world_test_capture(5); /* Spoke 4: Volcanic Crypt (Gargoyle & Iron Stalker) */
    if(f==120){world_load(5,0);camera=vec(0,1.7f,2.5f);yaw=0;world_cycle_weapon();}
    if(f==134)world_test_capture(6); /* Spoke 5: Mech & Relic Vault (Helmet & Lythos) */
    if(f==146){world_load(6,0);camera=vec(0,1.7f,2.5f);yaw=0;world_cycle_weapon();}
    if(f==160)world_test_capture(7); /* Spoke 6: Armory & Specimen Lab */
    if(f==172){world_gallery(1);encounter_on=walk_mode=0;model_id=7;lod=1;load_model();turn=0;zoom=4.8f;}
    if(f==186)world_test_capture(8);
    if(f==196){model_id=8;lod=1;load_model();}if(f==210)world_test_capture(9);
    if(f==220){model_id=9;lod=2;load_model();}if(f==234)world_test_capture(10);
    if(f==244){model_id=6;lod=0;load_model();}if(f==258)world_test_capture(11);
    if(f==266)world_gallery(0);if(f==270){world_load(0,0);}
}
#endif
