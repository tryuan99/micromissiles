#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "pico/common/led.h"
#include "pico/flash/flash.h"
#include "pico/stdlib.h"

// Flash pattern length in bytes.
#define FLASH_PATTERN_LENGTH 256

// Number of bytes per read.
#define FLASH_NUM_BYTES_PER_READ 64

// Maximum number of mismatches to print.
#define FLASH_MAX_NUM_PRINTED_MISMATCHES 16

// Pattern of bytes counting up from 0 to 255.
static uint8_t g_flash_pattern[FLASH_PATTERN_LENGTH];

// Read buffer.
static uint8_t g_flash_read_buffer[FLASH_NUM_BYTES_PER_READ];

int main(int argc, char** argv) {
  stdio_init_all();
  led_init();

  // Initialize the flash.
  flash_init();
  for (int i = 0; i < FLASH_PATTERN_LENGTH; ++i) {
    g_flash_pattern[i] = (uint8_t)i;
  }

  // Erase the flash.
  printf("Erasing the flash.\n");
  flash_erase();

  // Write the pattern to the entire flash.
  printf("Writing the pattern to the flash.\n");
  for (uint32_t address = 0; address < FLASH_SIZE;
       address += FLASH_PATTERN_LENGTH) {
    flash_write(address, g_flash_pattern, FLASH_PATTERN_LENGTH);
  }

  // Verify the pattern in the entire flash.
  printf("Verifying the pattern in the flash.\n");
  uint32_t num_mismatches = 0;
  for (uint32_t address = 0; address < FLASH_SIZE;
       address += FLASH_NUM_BYTES_PER_READ) {
    flash_read(address, g_flash_read_buffer, FLASH_NUM_BYTES_PER_READ);
    for (int i = 0; i < FLASH_NUM_BYTES_PER_READ; ++i) {
      const uint8_t expected =
          g_flash_pattern[(address + i) % FLASH_PATTERN_LENGTH];
      if (g_flash_read_buffer[i] != expected) {
        if (num_mismatches < FLASH_MAX_NUM_PRINTED_MISMATCHES) {
          printf("Mismatch at 0x%06lX: expected 0x%02X, read 0x%02X.\n",
                 (unsigned long)(address + i), expected,
                 g_flash_read_buffer[i]);
        }
        ++num_mismatches;
      }
    }
  }

  if (num_mismatches == 0) {
    printf("Verification passed.\n");
    led_on();
  } else {
    printf("Verification failed with %lu mismatches.\n",
           (unsigned long)num_mismatches);
  }
  while (true) {}
  return EXIT_SUCCESS;
}
