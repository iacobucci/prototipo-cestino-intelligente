# Makefile for Arduino Cestino Servo
FQBN ?= arduino:avr:uno
PORT ?= /dev/ttyACM0
SKETCH_DIR = cestino_servo
LIB_DIR = libraries

.PHONY: all compile upload monitor clean control paper plastic reset status

all:
	make compile
	make upload
	make monitor

compile:
	arduino-cli compile --fqbn $(FQBN) --libraries $(LIB_DIR) $(SKETCH_DIR)

upload: compile
	arduino-cli upload -p $(PORT) --fqbn $(FQBN) $(SKETCH_DIR)

monitor:
	arduino-cli monitor -p $(PORT) -c baudrate=115200

clean:
	rm -rf $(SKETCH_DIR)/build

# Controller Bash targets
control:
	./servo_control.sh -p $(PORT)

paper:
	./servo_control.sh -p $(PORT) paper

plastic:
	./servo_control.sh -p $(PORT) plastic

reset:
	./servo_control.sh -p $(PORT) reset

zero:
	./servo_control.sh -p $(PORT) zero $(DEG)

status:
	./servo_control.sh -p $(PORT) status
