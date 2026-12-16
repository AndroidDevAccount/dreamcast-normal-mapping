/* A pause/menu overlay never moves the player. Inspection saves and restores
 * the exact room, view and lamp state rather than spawning at an entrance. */
static void menu_resume(void){
    if(!encounter_on){gallery_model=model_id;world_gallery(0);}pause_mode=0;last_time=timer_us_gettime64();
}
static void menu_inspect(void){
    if(encounter_on){world_gallery(1);encounter_on=walk_mode=0;animation_active=0;free(animation_data);animation_data=NULL;animation_poses=NULL;model_id=gallery_model;lod=0;load_model();}
    pause_mode=0;
}
static void menu_input(cont_state_t *s,uint32_t pressed){
    if(pressed&CONT_START){if(pause_mode==1)menu_resume();else pause_mode=1;return;}
    if(pressed&CONT_B){if(pause_mode==1)menu_resume();else pause_mode=1;return;}
    if(pause_mode==1){
        if(pressed&CONT_DPAD_UP)menu_choice=(menu_choice+5)%6;
        if(pressed&CONT_DPAD_DOWN)menu_choice=(menu_choice+1)%6;
        if(pressed&CONT_A)switch(menu_choice){
            case 0:menu_resume();break;case 1:pause_mode=2;break;case 2:menu_inspect();break;
            case 3:pause_mode=3;break;case 4:pause_mode=4;break;
            case 5:if(!encounter_on)menu_resume();encounter_reset();world_load(0,0);pause_mode=0;break;
        }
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
        float lengths[6]={28,corridor_length,28,corridor_length,28,28},total=112+corridor_length*2,start=56;int active=encounter_on?room_id:room_before_gallery;
        for(int i=0;i<6;i++){float width=528*lengths[i]/total;rect(&ui_hdr,start,154,width-4,72,active==i?0xff315f62:0xff24323e,17,0,0,0,0);char label[16];snprintf(label,sizeof(label),"%d",i+1);text(start+8,172,label,0xffd7e9dd);start+=width;}
        float base=0;for(int i=0;i<active;i++)base+=lengths[i];V player=encounter_on?camera:gallery_return_camera;
        float x=56+(base+clamp(player.z+5,0,lengths[active]))*528/total;rect(&ui_hdr,x-3,138,6,102,0xffc8f08e,18,0,0,0,0);
        text(48,256,"1 ENTRY - 2 TRANSIT - 3 REACTOR",0xffc4d8d5);
        text(48,282,"4 CONTAINMENT - 5 TUNNEL - 6 DUNGEON",0xffc4d8d5);
        text(48,314,"YOU ARE HERE: THE GREEN MARKER",0xffa8d48e);
        text(48,346,"WALK TO ANY DOOR; DPAD UP OPENS IT.",0xff9db0c1);
        text(48,402,"B / START BACK",0xff91a7b8);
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
