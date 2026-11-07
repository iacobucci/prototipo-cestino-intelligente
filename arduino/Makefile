# Makefile for Arduino Cestino Servo
FQBN ?= arduino:avr:uno
PORT ?= /dev/ttyACM0
SKETCH_DIR = cestino_servo

.PHONY: all compile upload clean

all: compile

compile:
	arduino-cli compile --fqbn $(FQBN) $(SKETCH_DIR)

upload: compile
	arduino-cli upload -p $(PORT) --fqbn $(FQBN) $(SKETCH_DIR)

monitor:
	arduino-cli monitor -p $(PORT) -c baudrate=115200

clean:
	rm -rf $(SKETCH_DIR)/build
