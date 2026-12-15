/* Keep every original room face; project only clusters touching the view frustum. */
typedef struct {int x,z;V lo,hi;uint32_t first,count;} RoomBatch;
static RoomBatch room_batches[128];static int room_batch_count,room_visible_batches,room_clip_on=1;
static uint16_t *room_order,*room_visible;static uint8_t *room_mark,*room_group;
static void room_clip_release(void){free(room_order);free(room_visible);free(room_mark);free(room_group);room_order=room_visible=NULL;room_mark=room_group=NULL;room_batch_count=0;render_face_subset=NULL;render_project_mark=NULL;render_subset_count=0;}
static void room_clip_build(void){
    room_clip_release();Mesh *m=&room_mesh.m;if(!m->v)return;
    uint8_t *group=malloc(m->nf);room_order=malloc(m->nf*2);room_visible=malloc(m->nf*2);room_mark=malloc(m->nv);
    if(!group||!room_order||!room_visible||!room_mark){free(group);room_clip_release();return;}
    for(uint32_t f=0;f<m->nf;f++){MF *face=&m->f[f];V p=mul(add(add(m->v[face->a].p,m->v[face->b].p),m->v[face->c].p),1.0f/3);int x=(int)floorf(p.x/1.75f),z=(int)floorf(p.z/2.25f),batch=0;
        while(batch<room_batch_count&&(room_batches[batch].x!=x||room_batches[batch].z!=z))batch++;
        if(batch==room_batch_count){if(batch==128){free(group);room_clip_release();return;}room_batches[batch]=(RoomBatch){.x=x,.z=z,.lo={1e6,1e6,1e6},.hi={-1e6,-1e6,-1e6}};room_batch_count++;}
        RoomBatch *b=&room_batches[batch];group[f]=batch;b->count++;uint16_t ids[3]={face->a,face->b,face->c};
        for(int j=0;j<3;j++){V q=m->v[ids[j]].p;b->lo=vec(fminf(b->lo.x,q.x),fminf(b->lo.y,q.y),fminf(b->lo.z,q.z));b->hi=vec(fmaxf(b->hi.x,q.x),fmaxf(b->hi.y,q.y),fmaxf(b->hi.z,q.z));}}
    uint32_t at=0,cursor[128];for(int i=0;i<room_batch_count;i++){room_batches[i].first=at;cursor[i]=at;at+=room_batches[i].count;}
    for(uint32_t i=0;i<m->nf;i++)room_order[cursor[group[i]]++]=i;room_group=group;
}
static int room_batch_visible(const RoomBatch *b,V offset,float scale){
    int outside[5]={0};for(int i=0;i<8;i++){V p=vec(i&1?b->hi.x:b->lo.x,i&2?b->hi.y:b->lo.y,i&4?b->hi.z:b->lo.z);p=view(add(offset,vec(-p.x*scale,p.y*scale,-p.z*scale)));
        outside[0]+=p.z<.12f;outside[1]+=430*p.x+320*p.z<0;outside[2]+=430*p.x-320*p.z>0;outside[3]+=-430*p.y+240*p.z<0;outside[4]+=-430*p.y-240*p.z>0;}
    for(int i=0;i<5;i++)if(outside[i]==8)return 0;return 1;
}
static void room_clip_select(V offset,float scale){
    if(!room_order)room_clip_build();render_subset_count=0;room_visible_batches=0;
    if(!room_order||!room_clip_on)return;
    uint8_t visible[128]={0};for(int i=0;i<room_batch_count;i++){if(room_batch_visible(&room_batches[i],offset,scale)){visible[i]=1;room_visible_batches++;}}
    /* Keep the original submission order, including coincident room faces. */
    for(uint32_t f=0;f<room_mesh.m.nf;f++)if(visible[room_group[f]])room_visible[render_subset_count++]=f;
    render_face_subset=room_visible;render_project_mark=room_mark;
}
