/* Indexed rendering: one SH-4 FTRV projection and one lighting evaluation per
 * shared visible vertex. Fully visible triangles bypass generic clipping. */
static int project_fast(V p,pvr_vertex_t *v){
    projected_vertices++;
    float x=p.x,y=p.y,z=p.z,w;
    mat_trans_single3_nodivw(x,y,z,w);
    if(w<.12f){v->z=0;return 0;}
    float iz=1.0f/w;v->x=x*iz;v->y=y*iz;v->z=iz;return 1;
}
static int reject_screen(const pvr_vertex_t *a,const pvr_vertex_t *b,const pvr_vertex_t *c){
    return (a->x<0&&b->x<0&&c->x<0)||(a->x>640&&b->x>640&&c->x>640)||
           (a->y<0&&b->y<0&&c->y<0)||(a->y>480&&b->y>480&&c->y>480);
}
static void queue_fast(const pvr_vertex_t *a,const pvr_vertex_t *b,const pvr_vertex_t *c,const CV *ca,const CV *cb,const CV *cc,int mat){
    if(ndraw>=MAX_TRI){telemetry.overflow++;return;}
    DT *d=&draws[ndraw++];d->mat=mat;
    d->v[0]=*a;d->v[1]=*b;d->v[2]=*c;const CV *colors[3]={ca,cb,cc};
    int qs[3]={ca->bump&255,cb->bump&255,cc->bump&255};int lo=qs[0],hi=qs[0];
    for(int i=1;i<3;i++){if(qs[i]<lo)lo=qs[i];if(qs[i]>hi)hi=qs[i];}
    if(hi-lo>128){int q=qs[0]+(((qs[1]-qs[0]+128)&255)-128+((qs[2]-qs[0]+128)&255)-128)/3;q&=255;qs[0]=qs[1]=qs[2]=q;}
    for(int j=0;j<3;j++){d->v[j].flags=j==2?PVR_CMD_VERTEX_EOL:PVR_CMD_VERTEX;d->v[j].argb=colors[j]->color;d->v[j].oargb=0;d->spec[j]=colors[j]->spec;d->env_uv[j]=colors[j]->env_uv;d->bump[j]=(colors[j]->bump&0xffffff00)|qs[j];d->torch[j]=colors[j]->torch;}
}
static void render_static_quad(const StaticQuad *q){
    V n=q->n;float facing=dot(n,sub(camera,q->v[0].p));
    if(!q->two_sided&&facing<=0)return;
    if(q->two_sided&&facing<0)n=mul(n,-1);
    if(!gallery_environment&&(!encounter_on||room_is_industrial(room_id))){if(camera.z>12&&forward.z>=0&&q->center.z<10.5f)return;if(camera.z<12&&forward.z<0&&q->center.z>11.5f)return;}
    else if(fabsf(q->center.z-camera.z)>22)return;
    pvr_vertex_t pv[4];int valid=1;
    for(int i=0;i<4;i++){valid&=project_fast(q->v[i].p,&pv[i]);pv[i].u=q->v[i].u;pv[i].v=q->v[i].v;}
    if(valid&&reject_screen(&pv[0],&pv[1],&pv[2])&&reject_screen(&pv[2],&pv[1],&pv[3]))return;
    select_surface_light(q->center);
    CV cv[4];memset(cv,0,sizeof(cv));uint32_t angle=bump_on?bump_params(q->center,n,q->t,q->b):0;
    for(int i=0;i<4;i++){lighting(q->v[i].p,n,&cv[i].color,&cv[i].spec,&cv[i].bump);cv[i].torch=torch_irradiance(q->v[i].p,n);reflection_vertex(q->v[i].p,n,&cv[i]);cv[i].bump|=angle;cv[i].u=q->v[i].u;cv[i].v=q->v[i].v;}
    if(valid){queue_fast(&pv[0],&pv[1],&pv[2],&cv[0],&cv[1],&cv[2],q->mat);queue_fast(&pv[2],&pv[1],&pv[3],&cv[2],&cv[1],&cv[3],q->mat);}
    else{
        MV v[4];for(int i=0;i<4;i++){v[i]=q->v[i];v[i].n=n;cv[i].p=view(v[i].p);}
        MV a[3]={v[0],v[1],v[2]},b[3]={v[2],v[1],v[3]};CV ac[3]={cv[0],cv[1],cv[2]},bc[3]={cv[2],cv[1],cv[3]};
        submit(a,q->t,q->b,q->mat,1,ac);submit(b,q->t,q->b,q->mat,1,bc);
    }
}
static void environment(void){
    if(!static_environment_ready||static_environment_mode!=encounter_on||static_environment_room!=room_id){static_quad_count=0;capture_environment=1;build_environment();capture_environment=0;static_environment_ready=1;static_environment_mode=encounter_on;static_environment_room=room_id;}
    shading_environment=1;tri_count+=static_quad_count*2;
    for(int i=0;i<static_quad_count;i++)render_static_quad(&static_quads[i]);
    if(!encounter_on&&(forward.z>0||camera.z>12))service_robot();env_tris=tri_count;shading_environment=0;
}
/* Fuse object and camera transforms, then light only surviving vertices.
 * UV seams share projection work without welding their normals or textures. */
static V object_axis[3],object_translation;static float object_s,object_c;
static void ensure_world_vertex(uint32_t id){
    if(mesh_lit[id]&1)return;
    MV v=animation_active?animated_vertex(id):mesh.v[id];if(procedural_walk){v.p=walk_deform(v.p,v.p,0);v.n=norm(walk_deform(mesh.v[id].p,v.n,1));}V p=v.p;
    v.p=add(object_translation,add(add(mul(object_axis[0],p.x),mul(object_axis[1],p.y)),mul(object_axis[2],p.z)));
    v.n=rotate(v.n,object_s,object_c);
    if(model_viewmodel)v.n=add(add(mul(right,v.n.x),mul(up,v.n.y)),mul(forward,v.n.z));
    if((mesh.flags&2)&&dot(v.n,sub(camera,v.p))<0)v.n=mul(v.n,-1);
    mesh_world[id]=v;mesh_lit[id]|=1;
}
static void shade_model_vertex(int id,float s,float c){
    if(mesh_lit[id]&2)return;ensure_world_vertex(id);MV *v=&mesh_world[id];CV *cv=&mesh_cv[id];
    int cutout=fabsf(mesh_tangent[id].sign)>1.5f;
    if(shading_environment&&!model_viewmodel)select_surface_light(v->p);
    int old_shading=shading_environment;if(cutout)shading_environment=1;
    int old_bump=bump_on,old_extra=extra_on;if(model_force_gouraud)bump_on=extra_on=0;
    lighting(v->p,v->n,&cv->color,&cv->spec,&cv->bump);cv->torch=torch_irradiance(v->p,v->n);shading_environment=old_shading;
    if(cutout&&bump_on){uint32_t power=(cv->bump>>24)+((cv->bump>>16)&255);if(power>255)power=255;
        cv->color=0xff000000|(((((cv->color>>16)&255)*power)>>8)<<16)|(((((cv->color>>8)&255)*power)>>8)<<8)|(((cv->color&255)*power)>>8);}
    cv->env_uv=0;if(material_reflection[model_material])reflection_vertex(v->p,v->n,cv);
    if(bump_on&&!cutout){V local=mesh_tangent[id].t;if(procedural_walk)local=walk_deform(mesh.v[id].p,local,1);V t=rotate(local,s,c);if(model_viewmodel)t=add(add(mul(right,t.x),mul(up,t.y)),mul(forward,t.z));V b=mul(cross(v->n,t),mesh_tangent[id].sign<0?-1:1);cv->bump|=bump_params(v->p,v->n,t,b);}
    bump_on=old_bump;extra_on=old_extra;
    mesh_lit[id]|=2;
}
static void render_model_instance(V offset,float heading,float scale){
    if(!mesh.v||!mesh_pv)return;
    if(!model_viewmodel&&!shading_environment&&view(add(offset,vec(0,1.5f*scale,0))).z < -5*scale)return;
    select_surface_light(model_viewmodel?add(camera,mul(forward,.6f)):add(offset,vec(0,1.1f,0)));
    float s=sinf(heading),c=cosf(heading);object_s=s;object_c=c;memset(mesh_lit,0,mesh.nv);
    object_axis[0]=vec(c*scale,0,-s*scale);object_axis[1]=vec(0,scale,0);object_axis[2]=vec(s*scale,0,c*scale);object_translation=offset;
    if(model_viewmodel){
        for(int i=0;i<3;i++){V a=object_axis[i];object_axis[i]=add(add(mul(right,a.x),mul(up,a.y)),mul(forward,a.z));}
        object_translation=add(camera,add(add(mul(right,offset.x),mul(up,offset.y)),mul(forward,offset.z)));
    }
    matrix_t combined __attribute__((aligned(32)));float *out=(float*)combined,*screen=(float*)screen_matrix;
    for(int col=0;col<4;col++){V a=col==3?object_translation:object_axis[col];for(int row=0;row<4;row++)out[col*4+row]=screen[row]*a.x+screen[4+row]*a.y+screen[8+row]*a.z+(col==3?screen[12+row]:0);}
    mat_load(&combined);
    if(render_face_subset)memset(render_project_mark,0,mesh.nv);
    uint32_t entries=render_face_subset?render_subset_count*3:mesh.nv;
    for(uint32_t entry=0;entry<entries;entry++){
        uint32_t i=entry;if(render_face_subset){MF *f=&mesh.f[render_face_subset[entry/3]];i=entry%3==0?f->a:entry%3==1?f->b:f->c;if(render_project_mark[i])continue;render_project_mark[i]=1;}
        uint32_t ref=mesh_position_ref?mesh_position_ref[i]:i;
        if(!render_face_subset&&!animation_active&&ref<i){mesh_pv[i].x=mesh_pv[ref].x;mesh_pv[i].y=mesh_pv[ref].y;mesh_pv[i].z=mesh_pv[ref].z;}
        else{V p=animation_active?animated_position(i):mesh.v[i].p;if(procedural_walk)p=walk_deform(p,p,0);project_fast(p,&mesh_pv[i]);}
        mesh_pv[i].u=mesh.v[i].u;mesh_pv[i].v=mesh.v[i].v;
    }
    for(uint32_t face=0;face<(render_face_subset?render_subset_count:mesh.nf);face++){
        uint32_t i=render_face_subset?render_face_subset[face]:face;
        MF *f=&mesh.f[i];int a=f->a,b=f->b,cid=f->c;pvr_vertex_t *pa=&mesh_pv[a],*pb=&mesh_pv[b],*pc=&mesh_pv[cid];
        int fast=pa->z>0&&pb->z>0&&pc->z>0,alpha=cutout_material(model_material),cutout=model_material>=16||((f->pad&1)&&alpha>=0&&tex[alpha].c),two_sided=cutout||(mesh.flags&2);
        if(fast){float area=(pb->x-pa->x)*(pc->y-pa->y)-(pb->y-pa->y)*(pc->x-pa->x);if((two_sided?fabsf(area)<=.015f:area<=.015f)||reject_screen(pa,pb,pc))continue;}
        else{ensure_world_vertex(a);ensure_world_vertex(b);ensure_world_vertex(cid);V face=cross(sub(mesh_world[b].p,mesh_world[a].p),sub(mesh_world[cid].p,mesh_world[a].p));if(!two_sided&&dot(face,sub(camera,mesh_world[a].p))<0)continue;}
        shade_model_vertex(a,s,c);shade_model_vertex(b,s,c);shade_model_vertex(cid,s,c);
        int material=cutout?alpha:model_material;
        if(fast)queue_fast(pa,pb,pc,&mesh_cv[a],&mesh_cv[b],&mesh_cv[cid],material);
        else{
            MV v[3]={mesh_world[a],mesh_world[b],mesh_world[cid]};CV cv[3]={mesh_cv[a],mesh_cv[b],mesh_cv[cid]};
            for(int j=0;j<3;j++){cv[j].p=view(v[j].p);cv[j].u=v[j].u;cv[j].v=v[j].v;}
            submit(v,rotate(f->t,s,c),rotate(f->bn,s,c),material,two_sided,cv);
        }
    }
    mat_load(&screen_matrix);tri_count+=mesh.nf;
}
static void imported_model(void){render_model_instance(vec(0,.77f,3.5f),turn+PI,1);}
