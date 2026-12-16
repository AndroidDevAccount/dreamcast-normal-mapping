/* Native encounter slice: shared skeletal-pose bake, two independently moving
 * enemies, hitscan pistol, destructible point lights and a cone flashlight. */
typedef struct {V p;float heading,time,attack,cooldown,dead,hurt;int hp;} Enemy;
typedef struct {Enemy enemy[2];int hp,ammo,shots,hits,kills,reloads,initialized;float cooldown,reload,hurt,clock;V saved_camera;float saved_yaw,saved_pitch;} GameState;
typedef struct {uint32_t magic,frame,mode,actors,alive,shots,hits,kills,broken_lights,light_mask,ammo,reloads,player_hp,flashlight,attack_events,animation_frames,animation_changed,test_flags;float x0,z0,x1,z1,pose_probe,walk_distance,player_x,player_z;uint32_t captures;} EncounterStats;
static GameState game_state;volatile EncounterStats encounter_stats;
static uint8_t *animation_data;static const int16_t *animation_poses;static int animation_walk_frames,animation_attack_frames;
static float animation_walk_duration,animation_attack_duration;
static int active_pose0,active_pose1;static float active_pose_mix,active_fall,fall_s,fall_c;
static float pose_pos_u,pose_pos_t,pose_nrm_u,pose_nrm_t;
static V impact_position;static float impact_time;
static float hit_confirm_time;static V *hit_vertices;static uint32_t hit_capacity;
typedef struct{V p,velocity;float life,size;} BloodParticle;
static BloodParticle blood[40];static uint32_t blood_cursor,assisted_shots,blood_emitted;
static float game_clock(void){return game_state.clock;}
static int encounter_freeze;
static uint32_t live_lights(void){uint32_t mask=0;for(int i=0;i<4;i++)if(fixtures[i].on)mask|=1u<<i;return mask;}
static int room_has_zombies(int id){return id==1||id==3;}
static int __attribute__((unused)) blocks_enemy(V p){if(!room_has_zombies(room_id))return 0;for(int i=0;i<2;i++)if(game_state.enemy[i].hp>0){V d=sub(p,game_state.enemy[i].p);if(d.x*d.x+d.z*d.z<.62f*.62f)return 1;}return 0;}
static void encounter_reset(void){
    memset(&game_state,0,sizeof(game_state));memset((void*)&encounter_stats,0,sizeof(encounter_stats));
    game_state.initialized=1;game_state.hp=100;game_state.ammo=12;game_state.saved_camera=vec(0,1.7f,-2.8f);
    game_state.enemy[0]=(Enemy){.p={-1.5f,0,4},.heading=PI,.hp=3};
    game_state.enemy[1]=(Enemy){.p={1.6f,0,8.5f},.heading=PI,.time=.6f,.hp=3};
    for(int i=0;i<4;i++){fixtures[i].on=1;fixtures[i].broken_time=0;}
    camera=game_state.saved_camera;yaw=pitch=0;flashlight=1;gun_flash=impact_time=0;
}
static void encounter_start(int reset){
    if(reset||!game_state.initialized)encounter_reset();
    encounter_on=walk_mode=1;animation_active=0;model_id=model_count>3?3:0;lod=0;load_model();
    free(animation_data);animation_data=NULL;animation_poses=NULL;size_t bytes;
    animation_data=load_file("/cd/encounter/zombie.anim",&bytes);
    if(animation_data){uint32_t *h=(uint32_t*)animation_data;
        if(bytes<24||memcmp(h,"S9A1",4)||h[1]!=mesh.nv||bytes!=24+(size_t)h[1]*(h[2]+h[3])*18){fail("Animated mesh mismatch");free(animation_data);animation_data=NULL;}
        else{animation_walk_frames=h[2];animation_attack_frames=h[3];memcpy(&animation_walk_duration,animation_data+16,4);memcpy(&animation_attack_duration,animation_data+20,4);animation_poses=(const int16_t*)(animation_data+24);}}
    camera=game_state.saved_camera;yaw=game_state.saved_yaw;pitch=game_state.saved_pitch;
}
static MV animated_vertex(uint32_t index){
    MV v=mesh.v[index];if(!animation_poses)return v;
    const int16_t *a=animation_poses+((size_t)active_pose0*mesh.nv+index)*9;
    const int16_t *b=animation_poses+((size_t)active_pose1*mesh.nv+index)*9;
    v.p=vec(a[0]*pose_pos_u+b[0]*pose_pos_t,a[1]*pose_pos_u+b[1]*pose_pos_t,a[2]*pose_pos_u+b[2]*pose_pos_t);
    v.n=vec(a[3]*pose_nrm_u+b[3]*pose_nrm_t,a[4]*pose_nrm_u+b[4]*pose_nrm_t,a[5]*pose_nrm_u+b[5]*pose_nrm_t);
    V tangent=vec(a[6]*pose_nrm_u+b[6]*pose_nrm_t,a[7]*pose_nrm_u+b[7]*pose_nrm_t,a[8]*pose_nrm_u+b[8]*pose_nrm_t);
    if(active_fall>0){float s=fall_s,c=fall_c;v.p=vec(v.p.x,v.p.y*c-v.p.z*s,v.p.y*s+v.p.z*c);v.n=vec(v.n.x,v.n.y*c-v.n.z*s,v.n.y*s+v.n.z*c);tangent=vec(tangent.x,tangent.y*c-tangent.z*s,tangent.y*s+tangent.z*c);}
    mesh_tangent[index].t=tangent;
    if(index==mesh.nv/3)encounter_stats.pose_probe=v.p.y;
    return v;
}
static void set_enemy_pose(Enemy *e){
    float frame;
    if(e->attack>0){frame=clamp(1-e->attack/animation_attack_duration,0,.999f)*(animation_attack_frames-1);int i=(int)frame;active_pose0=animation_walk_frames+i;active_pose1=animation_walk_frames+(i+1<animation_attack_frames?i+1:i);active_pose_mix=frame-i;}
    else{frame=e->time/animation_walk_duration*animation_walk_frames;while(frame>=animation_walk_frames)frame-=animation_walk_frames;int i=(int)frame;active_pose0=i;active_pose1=(i+1)%animation_walk_frames;active_pose_mix=frame-i;}
    pose_pos_t=active_pose_mix*(1.0f/4096.0f);pose_pos_u=(1.0f-active_pose_mix)*(1.0f/4096.0f);
    pose_nrm_t=active_pose_mix*(1.0f/32767.0f);pose_nrm_u=(1.0f-active_pose_mix)*(1.0f/32767.0f);
    active_fall=clamp(e->dead/1.2f,0,1)*(PI*.5f);fall_s=sinf(active_fall);fall_c=cosf(active_fall);animation_active=animation_poses!=NULL;
}
static V animated_position(uint32_t index){
    if(!animation_poses)return mesh.v[index].p;
    const int16_t *a=animation_poses+((size_t)active_pose0*mesh.nv+index)*9,*b=animation_poses+((size_t)active_pose1*mesh.nv+index)*9;
    V p=vec(a[0]*pose_pos_u+b[0]*pose_pos_t,a[1]*pose_pos_u+b[1]*pose_pos_t,a[2]*pose_pos_u+b[2]*pose_pos_t);
    if(active_fall>0)p=vec(p.x,p.y*fall_c-p.z*fall_s,p.y*fall_s+p.z*fall_c);return p;
}
static void encounter_update(void){
    hit_confirm_time=fmaxf(0,hit_confirm_time-dt);
    door_cooldown=fmaxf(0,door_cooldown-dt);
    for(int i=0;i<40;i++)if(blood[i].life>0){blood[i].life-=dt;blood[i].velocity.y-=dt*4;blood[i].p=add(blood[i].p,mul(blood[i].velocity,dt));if(blood[i].p.y<.03f){blood[i].p.y=.03f;blood[i].velocity=vec(0,0,0);}}
    game_state.clock+=dt;game_state.cooldown=fmaxf(0,game_state.cooldown-dt);game_state.hurt=fmaxf(0,game_state.hurt-dt);gun_flash=fmaxf(0,gun_flash-dt);impact_time=fmaxf(0,impact_time-dt);
    if(game_state.reload>0){game_state.reload-=dt;if(game_state.reload<=0){game_state.ammo=12;game_state.reloads++;}}
    for(int i=0;i<4;i++)fixtures[i].broken_time=fmaxf(0,fixtures[i].broken_time-dt);
    if(!room_has_zombies(room_id)){world_update();return;}
    if(room_id==3)world_update();
    int alive=0;
    for(int i=0;i<2;i++){Enemy *e=&game_state.enemy[i];e->hurt=fmaxf(0,e->hurt-dt);if(e->hp<=0){e->dead+=dt;continue;}alive++;
        if(encounter_freeze)continue;
        e->cooldown=fmaxf(0,e->cooldown-dt);V target=camera;target.y=0;V d=sub(target,e->p);float dist=sqrtf(d.x*d.x+d.z*d.z);
        if(e->attack>0){float previous=e->attack;e->attack-=dt;if(previous>animation_attack_duration*.55f&&e->attack<=animation_attack_duration*.55f&&dist<1.4f&&game_state.hp>0){game_state.hp=(int)fmaxf(0,game_state.hp-12);game_state.hurt=.25f;encounter_stats.attack_events++;}continue;}
        if(game_state.hp<=0)continue;
        if(dist<1.05f&&e->cooldown<=0){e->attack=animation_attack_duration;e->cooldown=1.8f;continue;}
        if(room_has_divider(room_id)&&(e->p.z<10.7f)!=(camera.z<10.7f))target=vec(0,0,e->p.z<10.7f?11.5f:9.8f);
        d=sub(target,e->p);d.y=0;float len=sqrtf(dot(d,d));if(len>.85f){V step=mul(d,dt*.58f/len);V next=add(e->p,step);
            for(int j=0;j<2;j++)if(j!=i&&game_state.enemy[j].hp>0){V away=sub(next,game_state.enemy[j].p);float dd=dot(away,away);if(dd<.65f*.65f&&dd>.0001f)next=add(next,mul(norm(away),dt*.35f));}
            next.x=clamp(next.x,-3.4f,3.4f);next.z=clamp(next.z,-4.2f,room_length-6.0f);
            if(!room_has_divider(room_id)||next.z<10.3f||next.z>11.1f||fabsf(next.x)<1.25f){encounter_stats.walk_distance+=sqrtf(dot(sub(next,e->p),sub(next,e->p)));e->p=next;}
            e->heading=fast_angle(d.x,d.z);e->time+=dt;
        }
    }
    game_state.saved_camera=camera;game_state.saved_yaw=yaw;game_state.saved_pitch=pitch;
    encounter_stats.magic=0x53394543;encounter_stats.frame++;encounter_stats.mode=encounter_on;encounter_stats.actors=2;encounter_stats.alive=alive;encounter_stats.shots=game_state.shots;encounter_stats.hits=game_state.hits;encounter_stats.kills=game_state.kills;
    encounter_stats.light_mask=live_lights();encounter_stats.broken_lights=4-__builtin_popcount(live_lights());encounter_stats.ammo=game_state.ammo;encounter_stats.reloads=game_state.reloads;encounter_stats.player_hp=game_state.hp;encounter_stats.flashlight=flashlight;
    encounter_stats.x0=game_state.enemy[0].p.x;encounter_stats.z0=game_state.enemy[0].p.z;encounter_stats.x1=game_state.enemy[1].p.x;encounter_stats.z1=game_state.enemy[1].p.z;encounter_stats.player_x=camera.x;encounter_stats.player_z=camera.z;encounter_stats.animation_frames=active_pose0;encounter_stats.animation_changed|=1u<<(active_pose0%24);
}
static float ray_sphere(V origin,V dir,V center,float radius){V to=sub(center,origin);float t=dot(to,dir),d2=dot(to,to)-t*t;if(d2>radius*radius||t<0)return 1000;float near=t-fsqrt(radius*radius-d2);return near>0?near:1000;}
static float ray_world(V origin,V d){
    float hit=1000,t;
    if(fabsf(d.x)>.0001f){t=((d.x>0?4:-4)-origin.x)/d.x;if(t>0)hit=fminf(hit,t);}
    if(fabsf(d.y)>.0001f){t=((d.y>0?room_height:0)-origin.y)/d.y;if(t>0)hit=fminf(hit,t);}
    if(fabsf(d.z)>.0001f){t=((d.z>0?room_length-5:-5)-origin.z)/d.z;if(t>0)hit=fminf(hit,t);if(room_has_divider(room_id)){t=(10.7f-origin.z)/d.z;if(t>0){V p=add(origin,mul(d,t));if(fabsf(p.x)>1.6f||p.y>3.4f)hit=fminf(hit,t);}}}
    return hit;
}
static float ray_triangle(V origin,V direction,V a,V b,V c){
    V e1=sub(b,a),e2=sub(c,a),p=cross(direction,e2);float determinant=dot(e1,p);if(fabsf(determinant)<1e-7f)return 1000;
    float inverse=1/determinant;V t=sub(origin,a);float u=dot(t,p)*inverse;if(u<0||u>1)return 1000;
    V q=cross(t,e1);float v=dot(direction,q)*inverse;if(v<0||u+v>1)return 1000;
    float distance=dot(e2,q)*inverse;return distance>.001f?distance:1000;
}
static float ray_enemy(Enemy *enemy,V origin,V direction){
    if(mesh.nv>hit_capacity){free(hit_vertices);hit_vertices=malloc(mesh.nv*sizeof(V));hit_capacity=hit_vertices?mesh.nv:0;}if(!hit_vertices)return 1000;
    set_enemy_pose(enemy);float s=sinf(enemy->heading),c=cosf(enemy->heading);V lo=vec(1000,1000,1000),hi=vec(-1000,-1000,-1000);
    for(uint32_t i=0;i<mesh.nv;i++){V p=add(enemy->p,mul(rotate(animated_position(i),s,c),.62f));hit_vertices[i]=p;lo=vec(fminf(lo.x,p.x),fminf(lo.y,p.y),fminf(lo.z,p.z));hi=vec(fmaxf(hi.x,p.x),fmaxf(hi.y,p.y),fmaxf(hi.z,p.z));}
    float near=0,far=1000;for(int axis=0;axis<3;axis++){float o=((float*)&origin)[axis],d=((float*)&direction)[axis],mn=((float*)&lo)[axis],mx=((float*)&hi)[axis];if(fabsf(d)<1e-6f){if(o<mn||o>mx)return 1000;}else{float a=(mn-o)/d,b=(mx-o)/d;if(a>b){float tmp=a;a=b;b=tmp;}near=fmaxf(near,a);far=fminf(far,b);if(near>far)return 1000;}}
    float closest=1000;for(uint32_t i=0;i<mesh.nf;i++){MF *f=&mesh.f[i];float t=ray_triangle(origin,direction,hit_vertices[f->a],hit_vertices[f->b],hit_vertices[f->c]);closest=fminf(closest,t);}return closest;
}
static void emit_blood(V position,V direction){
    for(int i=0;i<13;i++){BloodParticle *p=&blood[blood_cursor++%40];float a=(i*2.399963f)+game_state.clock;
        p->p=position;p->velocity=add(mul(direction,.35f),vec(cosf(a)*(.4f+(i%3)*.2f),.5f+(i%4)*.25f,sinf(a)*.7f));p->life=.45f+(i%3)*.18f;p->size=.025f+(i%3)*.014f;blood_emitted++;}
}
static void encounter_fire(void){
    if(game_state.hp<=0||game_state.cooldown>0||game_state.reload>0)return;
    if(!game_state.ammo&&weapon_kind!=2){encounter_reload();return;}
    if(weapon_kind!=2)game_state.ammo--;game_state.shots++;game_state.cooldown=weapon_kind==1?.09f:weapon_kind==2?.5f:.28f;gun_flash=weapon_kind==2?0:.075f;
    V d=vec(sinf(yaw)*cosf(pitch),sinf(pitch),cosf(yaw)*cosf(pitch));float nearest=ray_world(camera,d);int actor=-1,lamp=-1;
    if(weapon_kind)nearest=fminf(nearest,weapon_kind==1?7:2.5f);
    for(int i=0;i<4;i++)if(fixtures[i].on){float t=ray_sphere(camera,d,fixtures[i].p,.42f);if(t<nearest){nearest=t;lamp=i;actor=-1;}}
    if(room_has_zombies(room_id))for(int i=0;i<2;i++)if(game_state.enemy[i].hp>0){float t=ray_enemy(&game_state.enemy[i],camera,d);if(t<nearest){nearest=t;actor=i;lamp=-1;}}
    if(actor<0&&lamp<0&&room_has_zombies(room_id)){
        float score=.98480775f;V assisted=d;float distance=nearest;int target=-1;
        for(int i=0;i<2;i++)if(game_state.enemy[i].hp>0)for(int j=0;j<3;j++){
            V point=add(game_state.enemy[i].p,vec(0,j==0?1.05f:j==1?1.38f:1.68f,0));V aim=norm(sub(point,camera));float alignment=dot(aim,d);if(alignment<score)continue;
            float hit=ray_enemy(&game_state.enemy[i],camera,aim);float limit=ray_world(camera,aim);if(weapon_kind)limit=fminf(limit,weapon_kind==1?7:2.5f);
            if(hit<limit&&hit<18){score=alignment;assisted=aim;distance=hit;target=i;}
        }
        if(target>=0){d=assisted;nearest=distance;actor=target;assisted_shots++;}
    }
    impact_position=add(camera,mul(d,nearest));impact_time=.15f;
    if(lamp>=0){fixtures[lamp].on=0;fixtures[lamp].broken_time=.45f;}
    if(actor>=0){Enemy *e=&game_state.enemy[actor];e->hp--;e->hurt=.18f;hit_confirm_time=.24f;emit_blood(impact_position,mul(d,-1));game_state.hits++;if(e->hp<=0){game_state.kills++;e->attack=0;}}
}
static void encounter_reload(void){if(game_state.hp>0&&game_state.ammo<12&&game_state.reload<=0)game_state.reload=1.05f;}
static void encounter_draw(void){
    world_characters();if(!room_has_zombies(room_id))return;
    shading_environment=0;
    for(int i=0;i<2;i++){Enemy *e=&game_state.enemy[i];if(e->dead>3)continue;set_enemy_pose(e);render_model_instance(add(e->p,vec(0,e->dead>0?.1f:0,0)),e->heading,.62f);}
    animation_active=0;
}
static V weapon_point(V local){return add(camera,add(add(mul(right,local.x),mul(up,local.y)),mul(forward,local.z)));}
static void weapon_box(V p,V s){
    V a=weapon_point(p),x=mul(right,s.x),y=mul(up,s.y),z=mul(forward,s.z);
    quad(a,x,y,2);quad(add(a,z),x,y,2);quad(a,z,y,2);quad(add(a,x),z,y,2);quad(add(a,y),x,z,2);quad(a,x,z,2);
}
static void encounter_weapon(void){
    world_weapon();return;
    float recoil=gun_flash>0?gun_flash*.5f:0,bob=sinf(game_clock()*6)*.007f,lower=game_state.reload>0?.12f:0;
    select_surface_light(add(camera,mul(forward,.5f)));
    weapon_box(vec(.18f,-.46f-lower+bob,.46f-recoil),vec(.09f,.23f,.13f));weapon_box(vec(.15f,-.25f-lower+bob,.46f-recoil),vec(.14f,.10f,.44f));weapon_box(vec(.20f,-.15f-lower+bob,.81f-recoil),vec(.04f,.025f,.05f));
}
static void world_glow(V world,float size,uint32_t tint){V p=view(world);if(p.z<.12f)return;float r=size*430/p.z;rect(&glow_hdr,320+p.x*430/p.z-r,240-p.y*430/p.z-r,2*r,2*r,tint,1/p.z,0,0,1,1);}
static void encounter_lamps(void){
    for(int i=0;i<40;i++)if(blood[i].life>0){V p=view(blood[i].p);if(p.z>.12f){float radius=blood[i].size*430/p.z;rect(&flat,320+p.x*430/p.z-radius,240-p.y*430/p.z-radius,radius*2,radius*2,0xffa51512,1/p.z,0,0,0,0);}}
    for(int i=0;i<4;i++){if(fixtures[i].on){world_glow(fixtures[i].p,.28f,0xffffe1ab);world_glow(fixtures[i].p,.85f,0xff9b753f);}else if(fixtures[i].broken_time>0){world_glow(fixtures[i].p,.8f,0xffffa65a);}}
    if(gun_flash>0){
        world_glow(weapon_point(vec(.2f,-.15f,.94f)),.17f,0xffffd477);
        if(weapon_kind==1)for(int i=0;i<9;i++){float t=i/8.0f;V p=weapon_point(vec(.23f+sinf(game_state.clock*35+i)*.03f,-.12f+t*.17f,1.1f+t*2.3f));world_glow(p,.13f+t*.24f,i<3?0xffffe29d:0xffe97918);}
    }
    if(impact_time>0)world_glow(impact_position,.14f,0xffffbd66);
    /* Color-coded glowing spoke portals in the Circular Hub, or return portal in each Spoke */
    if(room_id==0){
        static const uint32_t spoke_cols[6]={0xff38ff90,0xff48d8ff,0xffffc848,0xffff4e24,0xff4c7cff,0xffd068ff};
        world_glow(vec(0,1.1f,0),.55f,0xff40b8c8);
        for(int s=0;s<6;s++){
            float a=s*(PI/3.0f),sa=sinf(a),ca=cosf(a);
            V side=vec(ca,0,-sa);
            V base=vec(sa*8.8f,0,ca*8.8f);
            world_glow(add(base,vec(0,3.25f,0)),.48f,spoke_cols[s]);
            world_glow(add(add(base,mul(side,-1.2f)),vec(0,1.7f,0)),.22f,spoke_cols[s]);
            world_glow(add(add(base,mul(side,1.2f)),vec(0,1.7f,0)),.22f,spoke_cols[s]);
        }
    }else{
        /* Glowing cyan RETURN TO HUB portal at the entrance of every spoke */
        world_glow(vec(0,3.3f,-4.75f),.38f,0xff4cc6ff);
        world_glow(vec(-1.45f,1.8f,-4.75f),.18f,0xff3098d8);
        world_glow(vec(1.45f,1.8f,-4.75f),.18f,0xff3098d8);
        if(room_id==4){
            /* Fiery volcanic magma ember glows flanking the Gargoyle plinth */
            world_glow(vec(-2.6f,.65f,8.5f),.62f,0xffff4818);
            world_glow(vec(2.6f,.65f,8.5f),.62f,0xffff4818);
            world_glow(vec(0,.85f,21.5f),.75f,0xffff3810);
        }
    }
}
static void encounter_hud(void){
    world_hud();return;
    rect(&ui_hdr,18,16,604,74,0xc50a1119,9,0,0,0,0);rect(&ui_hdr,18,404,604,60,0xc50a1119,9,0,0,0,0);
    text(30,22,"SECTOR 9 / SALVAGE - CONTACT",0xff9bdecc);char b[120];
    snprintf(b,sizeof(b),"HEALTH %d   AMMO %d/12   CONTACTS %lu   LAMPS %lu",game_state.hp,game_state.ammo,(unsigned long)encounter_stats.alive,(unsigned long)__builtin_popcount(live_lights()));text(30,43,b,0xffdce4ea);
    snprintf(b,sizeof(b),"%2.1f FPS  %lu TRI  %d PASS  %.2f MB TEX",telemetry.fps100/100.0,(unsigned long)telemetry.visible_triangles,1+bump_on+extra_on,telemetry.texture_bytes/1048576.0);text(30,64,b,0xff98a8b3);
    text(30,411,"A FIRE  B FLASHLIGHT  X RELOAD  START INSPECT",0xffb9d3d9);text(30,433,"STICK WALK/TURN  L/R STRAFE  DPAD LOOK",0xff8eabb5);
    rect(&ui_hdr,315,239,10,2,impact_time>0?0xffffae61:0xff94d8cb,10,0,0,0,0);rect(&ui_hdr,319,235,2,10,0xff94d8cb,10,0,0,0,0);
    if(game_state.reload>0)text(260,350,"RELOADING",0xffc5d8df);
    if(game_state.hp<=0)text(100,190,"YOU DIED - Y TO RESTART",0xffff8a73);
    else if(game_state.kills>=2)text(100,190,"AREA CLEAR - Y TO RESTART",0xff9bdecc);
    if(game_state.hurt>0)rect(&ui_hdr,0,0,640,480,0x443d0705,11,0,0,0,0);
}
#ifdef S9_ENCOUNTERTEST
static void test_aim(V target){V d=norm(sub(target,camera));yaw=atan2f(d.x,d.z);pitch=atan2f(d.y,sqrtf(d.x*d.x+d.z*d.z));}
static void encounter_test_control(uint32_t frame){
    extra_on=bump_on=1;
    if(frame==12)capture(0);if(frame==44)capture(1);
    if(frame==55)encounter_freeze=1;
    int lamp=frame==60?0:frame==74?1:frame==88?2:frame==102?3:-1;
    if(lamp>=0){if(lamp==2)camera=vec(0,1.7f,12);test_aim(fixtures[lamp].p);game_state.cooldown=0;encounter_fire();}
    if(frame==110){camera=vec(0,1.7f,-2.8f);yaw=pitch=0;flashlight=0;}
    if(frame==125)capture(2);
    if(frame==140)flashlight=1;
    if(frame==155)capture(3);
    if(frame==170||frame==182||frame==194){test_aim(add(game_state.enemy[0].p,vec(0,1,0)));encounter_fire();}
    if(frame==200)encounter_reload();
    if(frame==205){encounter_freeze=0;game_state.enemy[1].p=add(camera,mul(forward,.9f));game_state.enemy[1].p.y=0;}
    telemetry.stage=frame/55;encounter_stats.captures=telemetry.captures;
}
#endif
