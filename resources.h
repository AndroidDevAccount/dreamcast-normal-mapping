/* Independently owned meshes share the indexed renderer and draw cache. */
typedef struct {Mesh m;MV *world;CV *cv;uint8_t *lit;pvr_vertex_t *pv;Tangent *tangent;uint16_t *refs;} MeshSlot;
static MeshSlot mesh_binding(void){return(MeshSlot){mesh,mesh_world,mesh_cv,mesh_lit,mesh_pv,mesh_tangent,mesh_position_ref};}
static void bind_mesh(MeshSlot s){mesh=s.m;mesh_world=s.world;mesh_cv=s.cv;mesh_lit=s.lit;mesh_pv=s.pv;mesh_tangent=s.tangent;mesh_position_ref=s.refs;}
static void destroy_mesh_slot(MeshSlot *s){free(s->m.v);free(s->world);free(s->cv);free(s->lit);free(s->pv);free(s->tangent);free(s->refs);memset(s,0,sizeof(*s));}
static void free_material(int id){Tex *t=&tex[id];if(t->c)pvr_mem_free(t->c);if(t->n)pvr_mem_free(t->n);if(t->s&&t->s!=tex[0].s)pvr_mem_free(t->s);memset(t,0,sizeof(*t));int alpha=cutout_material(id);if(alpha>=0)free_material(alpha);}
static void load_mesh_slot(MeshSlot *slot,const char *path){
    destroy_mesh_slot(slot);size_t size;uint32_t *raw=load_file(path,&size);if(!raw)return;
    uint32_t nv=raw[1],nf=raw[2];
    if(size<16||memcmp(raw,"S9M1",4)||nv>65535||nf>40000||size!=16+(size_t)(nv+nf)*32){free(raw);fail("Room/prop mesh bounds");return;}
    memmove(raw,(char*)raw+16,size-16);slot->m=(Mesh){(MV*)raw,(MF*)((char*)raw+nv*32),nv,nf,size,0};
    slot->world=malloc(nv*sizeof(MV));slot->cv=calloc(nv,sizeof(CV));slot->lit=malloc(nv);slot->pv=memalign(32,nv*sizeof(pvr_vertex_t));slot->tangent=calloc(nv,sizeof(Tangent));V *bn=calloc(nv,sizeof(V));
    if(!slot->world||!slot->cv||!slot->lit||!slot->pv||!slot->tangent||!bn){free(bn);fail("Room/prop cache allocation");return;}
    for(uint32_t i=0;i<nf;i++){MF f=slot->m.f[i];uint16_t ids[3]={f.a,f.b,f.c};for(int j=0;j<3;j++){int id=ids[j];slot->tangent[id].t=add(slot->tangent[id].t,f.t);bn[id]=add(bn[id],f.bn);}}
    for(uint32_t i=0;i<nv;i++){V n=slot->m.v[i].n,t=slot->tangent[i].t;t=norm(sub(t,mul(n,dot(t,n))));slot->tangent[i].t=t;slot->tangent[i].sign=dot(cross(n,t),bn[i])<0?-1:1;}free(bn);
    slot->refs=position_references(&slot->m);tag_cutout(&slot->m,slot->tangent);
}
static void load_material(int id,const char *base,int color_size,int normal_size,int reflect,int spec_size){
    free_material(id);Tex *t=&tex[id];char path[160];t->size=color_size;t->normal_size=normal_size;
    snprintf(path,sizeof(path),"%s/c.rgb",base);t->c=load_txr(path,color_size*color_size*2);
    snprintf(path,sizeof(path),"%s/n.sr",base);t->n=load_txr(path,normal_size*normal_size*2);
    material_reflection[id]=reflect;
    if(reflect)t->s=tex[0].s;
    else if(spec_size){snprintf(path,sizeof(path),"%s/s.rgb",base);t->s=load_txr(path,spec_size*spec_size*2);}
    make_headers(t,reflect?128:spec_size);
    snprintf(path,sizeof(path),"%s/a.argb",base);load_cutout(id,path,color_size);
}
static void render_slot(MeshSlot *slot,int material,V offset,float heading,float scale,int environment){
    if(!slot->m.v)return;MeshSlot previous=mesh_binding();int old_mat=model_material,old_animation=animation_active,old_shading=shading_environment;
    bind_mesh(*slot);model_material=material;animation_active=0;shading_environment=environment;
    render_model_instance(offset,heading,scale);
    bind_mesh(previous);model_material=old_mat;animation_active=old_animation;shading_environment=old_shading;
}
static void render_slot_anim(MeshSlot *slot,int material,V offset,float heading,float scale,int anim){
    if(!slot->m.v)return;MeshSlot previous=mesh_binding();int old_mat=model_material,old_animation=animation_active,old_shading=shading_environment;
    bind_mesh(*slot);model_material=material;animation_active=anim;shading_environment=0;
    render_model_instance(offset,heading,scale);
    bind_mesh(previous);model_material=old_mat;animation_active=old_animation;shading_environment=old_shading;
}
static uint32_t texture_allocation(void){
    uint32_t bytes=256*256*2+64*64*2;
    for(int i=0;i<32;i++){Tex *t=&tex[i];if(t->c)bytes+=t->size*t->size*2;if(t->n){int n=t->normal_size?t->normal_size:t->size;bytes+=n*n*2;}if(t->s&&(i==0||t->s!=tex[0].s))bytes+=(i==1?256*256:128*128)*2;}
    return bytes;
}
