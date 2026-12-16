TARGET = build/sector9.elf
include $(KOS_BASE)/Makefile.rules
KOS_CFLAGS += -std=gnu11 -O3 -ffast-math -Wall -Wextra -Wno-unused-parameter -Wno-misleading-indentation
HEADERS = renderer_fast.h encounter.h resources.h worlds.h music.h pause_menu.h pose_rig.h room_clusters.h lab_museum.h
all: $(TARGET) build/sector9-test.elf build/sector9-tour.elf build/sector9-encounter-test.elf build/sector9-world-test.elf
build/main.o: main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -c $< -o $@
build/main-test.o: main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -DS9_AUTOTEST=1 -c $< -o $@
build/main-tour.o: main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -DS9_TOURTEST=1 -c $< -o $@
build/main-encounter-test.o: main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -DS9_ENCOUNTERTEST=1 -c $< -o $@
build/main-world-test.o: main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -DS9_WORLDTEST=1 -c $< -o $@
S9_WRAP = -Wl,--wrap=pvr_sync_reg_buffer
$(TARGET): build/main.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(S9_WRAP) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/sector9-test.elf: build/main-test.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(S9_WRAP) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/sector9-tour.elf: build/main-tour.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(S9_WRAP) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/sector9-encounter-test.elf: build/main-encounter-test.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(S9_WRAP) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/sector9-world-test.elf: build/main-world-test.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(S9_WRAP) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
.PHONY: all
LAB_LDFLAGS = -Wl,--wrap=pvr_sync_reg_buffer
build/hardware-lab.o: hardware_lab.c main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -Wno-unused-function -c $< -o $@
build/sector9-hardware-lab.elf: build/hardware-lab.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(LAB_LDFLAGS) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/hardware-lab-test.o: hardware_lab.c main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -Wno-unused-function -DS9_LABTEST=1 -c $< -o $@
build/sector9-hardware-lab-test.elf: build/hardware-lab-test.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(LAB_LDFLAGS) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
build/hardware-lava-test.o: hardware_lab.c main.c $(HEADERS)
	$(KOS_CC) $(KOS_CFLAGS) -Wno-unused-function -DS9_LABTEST=1 -DS9_LAVATEST=1 -c $< -o $@
build/sector9-lava-test.elf: build/hardware-lava-test.o
	$(KOS_CC) $(KOS_CFLAGS) $(KOS_LDFLAGS) $(LAB_LDFLAGS) -o $@ $(KOS_START) $^ $(OBJEXTRA) $(KOS_LIBS)
