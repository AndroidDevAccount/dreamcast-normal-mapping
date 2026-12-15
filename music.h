/* Hardware AICA ADPCM: the SH-4 copies encoded blocks, with no MP3 decoder. */
#include <dc/sound/stream.h>
static uint8_t *music_data;static size_t music_bytes,music_position;
static uint8_t music_buffer[32768] __attribute__((aligned(32)));
static snd_stream_hnd_t music_stream=SND_STREAM_INVALID;
volatile uint32_t music_fills,music_errors,music_playing;
static void *music_callback(snd_stream_hnd_t h,int requested,int *received){
    if(requested>(int)sizeof(music_buffer)||!music_bytes){*received=0;music_errors++;return NULL;}
    size_t copied=0;while(copied<(size_t)requested){size_t n=fminf(music_bytes-music_position,requested-copied);memcpy(music_buffer+copied,music_data+music_position,n);copied+=n;music_position=(music_position+n)%music_bytes;}
    *received=requested;music_fills++;return music_buffer;
}
static void *music_thread(void *unused){for(;;){if(music_stream!=SND_STREAM_INVALID){if(snd_stream_poll(music_stream)<0)music_errors++;}thd_sleep(20);}return NULL;}
static void music_init(void){
    music_data=load_file("/cd/music.adp",&music_bytes);if(!music_data)return;
    if(snd_stream_init_ex(1,32768)){music_errors++;return;}music_stream=snd_stream_alloc(music_callback,32768);
    if(music_stream==SND_STREAM_INVALID){music_errors++;return;}
    snd_stream_volume(music_stream,105);snd_stream_start_adpcm(music_stream,22050,0);music_playing=1;thd_create(0,music_thread,NULL);
}
