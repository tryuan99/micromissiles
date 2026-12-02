// The MX25V1635F chip is a 16 Mbit serial NOR flash memory.

#ifndef PICO_FLASH_FLASH_H_
#define PICO_FLASH_FLASH_H_

#include <stddef.h>
#include <stdint.h>

// Flash size in bytes.
#define FLASH_SIZE (2 * 1024 * 1024)

// Flash page size in bytes.
#define FLASH_PAGE_SIZE 256

// Initialize the flash.
void flash_init(void);

// Erase the entire flash. This function blocks until the erase completes.
void flash_erase(void);

// Read data from the flash starting at the given address. Return the number of
// bytes read or -1 on failure.
int flash_read(uint32_t address, void* buffer, size_t length);

// Write data to the flash starting at the given address. The flash must have
// been erased. Return the number of bytes written or -1 on failure.
int flash_write(uint32_t address, const void* data, size_t length);

#endif  // PICO_FLASH_FLASH_H_
