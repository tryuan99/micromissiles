#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "pico/common/led.h"
#include "pico/flash/flash.h"
#include "pico/stdlib.h"

// Number of bytes per read.
#define FLASH_NUM_BYTES_PER_READ 64

// Number of bytes per printed line.
#define FLASH_NUM_BYTES_PER_LINE 64

// Read buffer.
static uint8_t g_flash_read_buffer[FLASH_NUM_BYTES_PER_READ];

int main(int argc, char** argv) {
  stdio_init_all();
  led_init();

  // Initialize the flash.
  flash_init();

  // Read the entire flash and print it.
  for (uint32_t address = 0; address < FLASH_SIZE;
       address += FLASH_NUM_BYTES_PER_READ) {
    flash_read(address, g_flash_read_buffer, FLASH_NUM_BYTES_PER_READ);
    for (int i = 0; i < FLASH_NUM_BYTES_PER_READ; ++i) {
      if (i % FLASH_NUM_BYTES_PER_LINE == 0) {
        printf("%06lX:", (unsigned long)(address + i));
      }
      printf(" %02X", g_flash_read_buffer[i]);
      if (i % FLASH_NUM_BYTES_PER_LINE == FLASH_NUM_BYTES_PER_LINE - 1) {
        printf("\n");
      }
    }
  }

  led_on();
  while (true) {}
  return EXIT_SUCCESS;
}
