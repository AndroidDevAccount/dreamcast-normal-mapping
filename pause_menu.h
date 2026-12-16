/* A pause/menu overlay never moves the player. Inspection saves and restores
 * the exact room, view and lamp state rather than spawning at an entrance. */
static void menu_resume(void){
    if(!encounter_on){gallery_model=model_id;world_gallery(0);}pause_mode=0;last_time=timer_us_gettime64();
}
static void menu_inspect(void){
    if(encounter_on){world_gallery(1);encounter_on=walk_mode=0;animation_active=0;free(animation_data);animation_data=NULL;animation_poses=NULL;model_id=gallery_model;lod=0;load_model();}
    pause_mode=0;
}
static int map_choice;
static void menu_input(cont_state_t *s,uint32_t pressed){
    if(pressed&CONT_START){if(pause_mode==1)menu_resume();else pause_mode=1;return;}
    if(pressed&CONT_B){if(pause_mode==1)menu_resume();else pause_mode=1;return;}
    if(pause_mode==1){
        if(pressed&CONT_DPAD_UP)menu_choice=(menu_choice+5)%6;
        if(pressed&CONT_DPAD_DOWN)menu_choice=(menu_choice+1)%6;
        if(pressed&CONT_A)switch(menu_choice){
            case 0:menu_resume();break;case 1:pause_mode=2;map_choice=room_id;break;case 2:menu_inspect();break;
            case 3:pause_mode=3;break;case 4:pause_mode=4;break;
            case 5:if(!encounter_on)menu_resume();encounter_reset();world_load(0,0);pause_mode=0;break;
        }
    }else if(pause_mode==2){
        if(pressed&CONT_DPAD_UP)map_choice=(map_choice+WORLD_ROOM_COUNT-1)%WORLD_ROOM_COUNT;
        if(pressed&CONT_DPAD_DOWN)map_choice=(map_choice+1)%WORLD_ROOM_COUNT;
        if(pressed&CONT_A){if(!encounter_on)menu_resume();world_load(map_choice,0);pause_mode=0;}
    }else if(pause_mode==3){
        if(pressed&CONT_A)bump_on=!bump_on;if(pressed&CONT_X)extra_on=!extra_on;if(pressed&CONT_Y)invert_look=!invert_look;
    }
}
static void menu_draw(void){
    rect(&ui_hdr,0,0,640,480,0xcc03080d,15,0,0,0,0);rect(&ui_hdr,28,32,584,416,0xee0c1721,16,0,0,0,0);
    text(48,49,pause_mode==2?"SECTOR 9 / AREA MAP":pause_mode==3?"SECTOR 9 / GRAPHICS":pause_mode==4?"SECTOR 9 / CONTROLS":"SECTOR 9 / PAUSED",0xffa6e2d2);
    if(pause_mode==1){
        const char *items[]={"RESUME EXPLORATION","AREA MAP","INSPECT MODELS","GRAPHICS OPTIONS","CONTROLLER HELP","RESTART ENCOUNTER"};
        for(int i=0;i<6;i++){if(menu_choice==i)rect(&ui_hdr,44,98+i*40,550,31,0xff1d3e49,17,0,0,0,0);text(58,103+i*40,items[i],menu_choice==i?0xffe8fff6:0xff91a7b8);}
        text(48,391,"DPAD SELECT  A CONFIRM  B / START RESUME",0xff91a7b8);
    }else if(pause_mode==2){
        int active=encounter_on?room_id:room_before_gallery;
        /* Visual Hub-and-Spoke schematic on the right + fast-travel list on the left */
        static const uint32_t scol[6]={0xff38ff90,0xff48d8ff,0xffffc848,0xffff4e24,0xff4c7cff,0xffd068ff};
        float hx=488,hy=230;
        rect(&ui_hdr,hx-24,hy-24,48,48,active==0?0xff38b896:0xff243a47,17,0,0,0,0);
        text(hx-14,hy-8,"HUB",0xffe8fff6);
        for(int s=0;s<6;s++){
            float a=s*(PI/3.0f);float sx=hx+sinf(a)*72,sy=hy-cosf(a)*72;
            rect(&ui_hdr,sx-14,sy-14,28,28,active==s+1?scol[s]:0xff24323e,17,0,0,0,0);
            char num[4];snprintf(num,sizeof(num),"%d",s+1);text(sx-4,sy-8,num,active==s+1?0xff081218:0xffd7e9dd);
        }
        for(int i=0;i<WORLD_ROOM_COUNT;i++){
            uint32_t bg=map_choice==i?0xff1d3e49:active==i?0xff1a2f34:0x00000000;
            if(bg)rect(&ui_hdr,44,86+i*38,340,30,bg,17,0,0,0,0);
            text(52,92+i*38,room_names[i],map_choice==i?0xffe8fff6:active==i?0xffa8e89e:0xff98adb8);
        }
        text(48,370,"WALK INTO ANY GLOWING SPOKE FROM HUB",0xff9db0c1);
        text(48,402,"DPAD SELECT  A FAST-TRAVEL  B BACK",0xff91a7b8);
    }else if(pause_mode==3){
        text(48,118,bump_on?"A  NORMAL MAPPING: ON":"A  NORMAL MAPPING: OFF",0xffd5dfde);
        text(48,164,extra_on?"X  REFLECTION / HIGHLIGHT PASS: ON":"X  REFLECTION / HIGHLIGHT PASS: OFF",0xffd5dfde);
        text(48,210,invert_look?"Y  INVERT LOOK Y-AXIS: ON":"Y  INVERT LOOK Y-AXIS: OFF",0xffd5dfde);
        text(48,278,"NORMAL MAPPING + CIRCULAR FLASHLIGHT ON.",0xff9db0c1);
        text(48,310,"HIGHLIGHTS OFF BY DEFAULT FOR MAX FPS.",0xff9db0c1);
        text(48,402,"B / START BACK",0xff91a7b8);
    }else{
        const char *lines[]={"DREAMCAST: Y/A FORWARD/BACK  X/B STRAFE","ANALOG STICK LOOKS LEFT/RIGHT AND UP/DOWN","R FIRE   L FLASHLIGHT","DPAD UP USE/TALK   DOWN RELOAD","DPAD LEFT WEAPON   RIGHT MAP","START PAUSE / INSPECTION / OPTIONS","PS5: TRIANGLE/CROSS MOVE, SQUARE/CIRCLE STRAFE","LEFT STICK LOOKS; R2 FIRE; L2 FLASHLIGHT"};
        for(int i=0;i<8;i++)text(45,105+i*34,lines[i],i<6?0xffd5dfde:0xff9bd4c7);
        text(48,412,"B / START BACK",0xff91a7b8);
    }
}
