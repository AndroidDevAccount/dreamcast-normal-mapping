/* Authored procedural leg rig for static knight sources; no downloaded walk clip. */
static V walk_deform(V p,V direction,int is_direction){
    V result=is_direction?direction:p;float y=p.y;
    if(y<1.6f&&fabsf(p.x)<.9f){int side=p.x>0;float weight=clamp((1.6f-y)/.3f,0,1);
        if(procedural_walk==2)weight*=clamp((.32f-p.z)*4,0,1); /* Keep the cloak on the pelvis. */
        V q=is_direction?direction:sub(p,vec(side?.26f:-.26f,1.45f,0));
        if(y<.8f){float k=clamp((.8f-y)/.18f,0,1);V r=q;if(!is_direction)r.y+=.7f;V v=vec(r.x,r.y*walk_knee_c[side]-r.z*walk_knee_s[side],r.y*walk_knee_s[side]+r.z*walk_knee_c[side]);if(!is_direction)v.y-=.7f;q=add(q,mul(sub(v,q),k));}
        V r=vec(q.x,q.y*walk_c[side]-q.z*walk_s[side],q.y*walk_s[side]+q.z*walk_c[side]);if(!is_direction)r=add(r,vec(side?.26f:-.26f,1.45f,0));result=add(result,mul(sub(r,result),weight));
    }if(!is_direction){result.y+=walk_bob;procedural_motion_max=fmaxf(procedural_motion_max,fabsf(result.y-p.y)+fabsf(result.z-p.z));}return result;
}
static void set_procedural_walk(int mode,float phase){procedural_walk=mode;walk_bob=.025f*(1-cosf(phase*2));for(int i=0;i<2;i++){float p=phase+(i?PI:0),a=sinf(p)*.25f,k=fmaxf(0,-sinf(p))*.3f;walk_s[i]=sinf(a);walk_c[i]=cosf(a);walk_knee_s[i]=sinf(k);walk_knee_c[i]=cosf(k);}}
