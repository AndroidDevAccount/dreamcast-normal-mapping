/* A walkable gallery: every asset has a fixed exhibit, with native 3D distance
 * meshes and one original detailed mesh streamed into the closest bay. */
static MeshSlot museum_proxy[16];static int museum_ready,museum_current=-1,museum_lod,museum_rotate;
static V museum_positions[16];static volatile uint32_t museum_visits,museum_loads,museum_proxy_draws,museum_full_draws;
static float museum_heading[16];
static volatile float museum_walk_distance;
static void museum_release(void){for(int i=0;i<16;i++)destroy_mesh_slot(&museum_proxy[i]);museum_ready=0;museum_current=-1;gallery_environment=0;}
static void museum_initialize(void){
    museum_release();museum_lod=0;gallery_environment=1;walk_mode=1;encounter_on=0;room_id=0;camera=vec(0,1.7f,-3);yaw=pitch=0;room_length=104;
    for(int i=0;i<16;i++){char path[96];snprintf(path,sizeof(path),"/cd/museum/p%d.bin",i);load_mesh_slot(&museum_proxy[i],path);
        Tex *t=&tex[16+i];t->size=64;snprintf(path,sizeof(path),"/cd/museum/c%d.argb",i);t->c=load_txr(path,64*64*2);pvr_poly_cxt_t c;pvr_poly_cxt_txr(&c,PVR_LIST_PT_POLY,PVR_TXRFMT_ARGB1555|PVR_TXRFMT_TWIDDLED,64,64,t->c,PVR_FILTER_BILINEAR);c.gen.culling=PVR_CULLING_NONE;c.txr.env=PVR_TXRENV_MODULATEALPHA;pvr_poly_compile(&t->base,&c);
        museum_positions[i]=vec(i&1?2.25f:-2.25f,.22f,4+i*6);museum_heading[i]=i&1?PI*.5f:-PI*.5f;}
    static_quad_count=0;capture_environment=1;quad_two_sided=1;
    for(float z=-5;z<103;z+=3){quad(vec(-4,0,z),vec(8,0,0),vec(0,0,3),0);quad(vec(-4,4.8f,z),vec(0,0,3),vec(8,0,0),0);quad(vec(-4,0,z),vec(0,4.8f,0),vec(0,0,3),0);quad(vec(4,0,z),vec(0,0,3),vec(0,4.8f,0),0);}
    for(int i=0;i<16;i++){V p=museum_positions[i];box(vec(p.x-.8f,0,p.z-.8f),vec(1.6f,.2f,1.6f),0);}
    capture_environment=0;museum_ready=1;
}
static void museum_update(void){
    int closest=0;float distance=1e8f;for(int i=0;i<16;i++){V d=sub(camera,museum_positions[i]);float dd=d.x*d.x+d.z*d.z;if(dd<distance){distance=dd;closest=i;}}
    if(closest!=museum_current||museum_lod!=lod){lab_model=closest;lab_lod=museum_lod<catalog[closest].lods?museum_lod:catalog[closest].lods-1;museum_lod=lab_lod;lab_load_subject();museum_current=closest;museum_visits|=1u<<closest;museum_loads++;}
    if(museum_rotate)museum_heading[museum_current]+=dt*.6f;
}
static void museum_scene(void){
    shading_environment=1;tri_count+=static_quad_count*2;for(int i=0;i<static_quad_count;i++)render_static_quad(&static_quads[i]);shading_environment=0;
    for(int i=0;i<16;i++){V p=museum_positions[i],v=view(add(p,vec(0,1.2f,0)));if(v.z< -2.5f||v.z>23||fabsf(v.x)>v.z*.95f+3)continue;
        light=flashlight?flashlight_position:add(p,vec(-1.3f,3.2f,-2.2f));selected_power=flashlight?3:1.4f;selected_color=vec(.9f,.94f,1);
        if(i==museum_current){model_material=1;render_model_instance(p,museum_heading[i],.74f);museum_full_draws++;}
        else{model_force_gouraud=1;render_slot(&museum_proxy[i],16+i,p,museum_heading[i],.74f,0);model_force_gouraud=0;museum_proxy_draws++;}}
}
static void museum_labels(void){
    for(int i=0;i<16;i++){V p=view(add(museum_positions[i],vec(0,2.65f,0)));if(p.z<1||p.z>17)continue;float x=320+p.x*430/p.z,y=240-p.y*430/p.z;if(x<30||x>610||y<115||y>350)continue;
        char label[100];snprintf(label,sizeof(label),"%02d %s",i+1,catalog[i].name);text(x-strlen(label)*4.5f,y,label,i==museum_current?0xffb9efe0:0xff9caeb6);}
}
static void museum_input(cont_state_t *s,uint32_t pressed){
    float ax=s->joyx/128.0f,ay=s->joyy/128.0f;if(fabsf(ax)<.15f)ax=0;if(fabsf(ay)<.15f)ay=0;yaw+=ax*dt*2;pitch=clamp(pitch-ay*dt*1.5f,-1.1f,1.1f);
    float f=((s->buttons&CONT_Y)?1:0)-((s->buttons&CONT_A)?1:0),side=((s->buttons&CONT_B)?1:0)-((s->buttons&CONT_X)?1:0),gain=f&&side?.70710678f:1;V next=add(camera,mul(vec(sinf(yaw)*f+cosf(yaw)*side,0,cosf(yaw)*f-sinf(yaw)*side),dt*3.2f*gain));
    next.x=clamp(next.x,-3.55f,3.55f);next.z=clamp(next.z,-4,101);int blocked=0;for(int i=0;i<16;i++)if(fabsf(next.x-museum_positions[i].x)<.95f&&fabsf(next.z-museum_positions[i].z)<.95f)blocked=1;if(!blocked){V d=sub(next,camera);museum_walk_distance+=fsqrt(dot(d,d));camera=next;}
    int left=s->ltrig>100,right_trigger=s->rtrig>100;if(left&&!lab_left_trigger)flashlight=!flashlight;if(right_trigger&&!lab_right_trigger)museum_rotate=!museum_rotate;lab_left_trigger=left;lab_right_trigger=right_trigger;
    if(pressed&CONT_DPAD_RIGHT)lab_cycle_pass();if(pressed&CONT_DPAD_LEFT)museum_lod=(museum_lod+1)%catalog[museum_current<0?0:museum_current].lods;if(pressed&CONT_DPAD_DOWN)museum_rotate=!museum_rotate;
}
