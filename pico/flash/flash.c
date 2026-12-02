#include "pico/flash/flash.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "hardware/gpio.h"
#include "pico/platform.h"
#include "pico/time.h"

// Number of CPU cycles to wait for each half of the serial clock period.
#define FLASH_SCLK_HALF_PERIOD_CYCLES 8

// Write in progress bit in the status register.
#define FLASH_STATUS_WIP 0x01

// Reset recovery time in microseconds.
#define FLASH_RESET_RECOVERY_TIME_US 100

// GPIO enumeration.
enum {
  GPIO_INVALID = -1,
  GPIO_FLASH_CS = 0,
  GPIO_FLASH_SCLK = 1,
  GPIO_FLASH_IO0 = 2,
  GPIO_FLASH_IO1 = 3,
  GPIO_FLASH_IO2 = 4,
  GPIO_FLASH_IO3 = 5,
};

// Flash instruction enumeration.
typedef enum {
  FLASH_INSTRUCTION_PAGE_PROGRAM = 0x02,
  FLASH_INSTRUCTION_READ = 0x03,
  FLASH_INSTRUCTION_READ_STATUS_REGISTER = 0x05,
  FLASH_INSTRUCTION_WRITE_ENABLE = 0x06,
  FLASH_INSTRUCTION_CHIP_ERASE = 0x60,
  FLASH_INSTRUCTION_RESET_ENABLE = 0x66,
  FLASH_INSTRUCTION_RESET = 0x99,
} flash_instruction_e;

// Initialize a GPIO pin as an output with the given value.
static inline void flash_init_output(const uint8_t gpio, const bool value) {
  gpio_init(gpio);
  gpio_put(gpio, value);
  gpio_set_dir(gpio, GPIO_OUT);
}

// Select the flash.
static inline void flash_select(void) { gpio_put(GPIO_FLASH_CS, false); }

// Deselect the flash.
static inline void flash_deselect(void) { gpio_put(GPIO_FLASH_CS, true); }

// Transmit and receive one byte in SPI mode 0 with the MSB first. Assume that
// the flash is selected.
static inline uint8_t flash_transfer_byte(const uint8_t tx_data) {
  uint8_t rx_data = 0;
  for (int bit = 7; bit >= 0; --bit) {
    gpio_put(GPIO_FLASH_IO0, (tx_data >> bit) & 0x1);
    busy_wait_at_least_cycles(FLASH_SCLK_HALF_PERIOD_CYCLES);
    gpio_put(GPIO_FLASH_SCLK, true);
    busy_wait_at_least_cycles(FLASH_SCLK_HALF_PERIOD_CYCLES);
    rx_data = (rx_data << 1) | gpio_get(GPIO_FLASH_IO1);
    gpio_put(GPIO_FLASH_SCLK, false);
  }
  return rx_data;
}

// Transmit the instruction and the address. Assume that the flash is selected.
static inline void flash_transmit_header(const flash_instruction_e instruction,
                                         const uint32_t address) {
  flash_transfer_byte(instruction);
  flash_transfer_byte((address >> 16) & 0xFF);
  flash_transfer_byte((address >> 8) & 0xFF);
  flash_transfer_byte(address & 0xFF);
}

// Send a single-byte instruction to the flash.
static inline void flash_send_instruction(
    const flash_instruction_e instruction) {
  flash_select();
  flash_transfer_byte(instruction);
  flash_deselect();
}

// Read the status register.
static inline uint8_t flash_read_status_register(void) {
  flash_select();
  flash_transfer_byte(FLASH_INSTRUCTION_READ_STATUS_REGISTER);
  const uint8_t status = flash_transfer_byte(0x00);
  flash_deselect();
  return status;
}

// Wait until the write in progress completes.
static inline void flash_wait_until_ready(void) {
  while (flash_read_status_register() & FLASH_STATUS_WIP) {}
}

// Reset the flash.
static inline void flash_reset(void) {
  flash_send_instruction(FLASH_INSTRUCTION_RESET_ENABLE);
  flash_send_instruction(FLASH_INSTRUCTION_RESET);
  sleep_us(FLASH_RESET_RECOVERY_TIME_US);
}

void flash_init(void) {
  // Initialize the SPI pins.
  flash_init_output(GPIO_FLASH_CS, true);
  flash_init_output(GPIO_FLASH_SCLK, false);
  flash_init_output(GPIO_FLASH_IO0, false);
  gpio_init(GPIO_FLASH_IO1);

  // Deassert the write protect and hold pins.
  flash_init_output(GPIO_FLASH_IO2, true);
  flash_init_output(GPIO_FLASH_IO3, true);

  flash_reset();
  flash_wait_until_ready();
}

void flash_erase(void) {
  flash_send_instruction(FLASH_INSTRUCTION_WRITE_ENABLE);
  flash_send_instruction(FLASH_INSTRUCTION_CHIP_ERASE);
  flash_wait_until_ready();
}

int flash_read(const uint32_t address, void* buffer, const size_t length) {
  if (buffer == NULL || address > FLASH_SIZE || length > FLASH_SIZE - address) {
    return -1;
  }

  uint8_t* output = (uint8_t*)buffer;
  flash_select();
  flash_transmit_header(FLASH_INSTRUCTION_READ, address);
  for (size_t i = 0; i < length; ++i) {
    output[i] = flash_transfer_byte(0x00);
  }
  flash_deselect();
  return (int)length;
}

int flash_write(const uint32_t address, const void* data, const size_t length) {
  if (data == NULL || address > FLASH_SIZE || length > FLASH_SIZE - address) {
    return -1;
  }

  // A page program wraps around within the page, so split the data at the page
  // boundaries.
  const uint8_t* input = (const uint8_t*)data;
  size_t offset = 0;
  while (offset < length) {
    const uint32_t page_address = address + offset;
    const size_t page_remaining =
        FLASH_PAGE_SIZE - page_address % FLASH_PAGE_SIZE;
    const size_t chunk_length =
        length - offset < page_remaining ? length - offset : page_remaining;
    flash_send_instruction(FLASH_INSTRUCTION_WRITE_ENABLE);
    flash_select();
    flash_transmit_header(FLASH_INSTRUCTION_PAGE_PROGRAM, page_address);
    for (size_t i = 0; i < chunk_length; ++i) {
      flash_transfer_byte(input[offset + i]);
    }
    flash_deselect();
    flash_wait_until_ready();
    offset += chunk_length;
  }
  return (int)length;
}
