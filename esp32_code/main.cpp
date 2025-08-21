#include <Arduino.h>
#include <driver/i2s.h>
#include <SPIFFS.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

// --- NeoPixel LED Configuration ---
#include <Adafruit_NeoPixel.h>
#define LED_PIN 48
#define NUMPIXELS 1
Adafruit_NeoPixel pixel(NUMPIXELS, LED_PIN, NEO_GRB + NEO_KHZ800);

// --- Microphone I2S Configuration ---
// These pins are for the INMP441 microphone input.
#define I2S_WS_MIC 4
#define I2S_SCK_MIC 5
#define I2S_SD_MIC 6
#define I2S_PORT_MIC I2S_NUM_0 // I2S Port for the microphone
#define I2S_SAMPLE_RATE (16000)
#define I2S_SAMPLE_BITS (16)
#define I2S_READ_LEN (16 * 1024)
#define RECORD_TIME (7) // Exactly 7 seconds
#define I2S_CHANNEL_NUM (1)
#define FLASH_RECORD_SIZE (I2S_CHANNEL_NUM * I2S_SAMPLE_RATE * I2S_SAMPLE_BITS / 8 * RECORD_TIME)

// --- Amplifier I2S Configuration ---
// These pins are for the MAX98357A audio amplifier playback.
#define I2S_AMP_LRC   40 // Left/Right Clock (Word Select)
#define I2S_AMP_BCLK  39 // Bit Clock
#define I2S_AMP_DOUT  38 // Data Out
#define I2S_AMP_PORT  I2S_NUM_1 // I2S Port for the audio amplifier
#define I2S_AMP_SAMPLE_RATE (16000)
#define I2S_AMP_BITS (16)
#define I2S_AMP_READ_LEN (1024) // Buffer size for playing back audio

// --- Button Configuration ---
#define BUTTON_PIN 1

// Global variables and semaphores
bool isWIFIConnected;
bool isSystemBusy = false; // New flag to prevent button press during operations
SemaphoreHandle_t recordSemaphore;

// Network credentials and server info
const char *ssid = "DIGISOL_ABS ";
const char *password = "Gangaram#1947";
const char *serverUrl = "https://ef7ab67679de.ngrok-free.app"; // Base URL for the server
const char *conci_id = "001";
const char* tempWavFilePath = "/temp_audio.wav";

// Function prototypes
void i2sInitMic();
void i2sInitAmp();
void recordAndUploadAudio(void *arg);
void buttonTask(void *pvParameters);
void i2s_adc_data_scale(uint8_t * d_buff, uint8_t* s_buff, uint32_t len);
void createWavHeader(byte *header, int wavSize);
void wifiConnect(void *pvParameters);
void cleanupSPIFFS();
void playWavFromUrl(const char* url);

// NeoPixel animation functions
void turn_led_off();


void setup() {
    Serial.begin(115200);
    delay(2000);

    Serial.println("ESP32 Voice Recorder Starting...");
    Serial.printf("Target recording size: %d bytes\n", FLASH_RECORD_SIZE);

    // Initialize NeoPixel
    pixel.begin();
    turn_led_off();
    
    // --- Configure button pin ---
    pinMode(BUTTON_PIN, INPUT_PULLUP);
    
    recordSemaphore = xSemaphoreCreateBinary();
    if (recordSemaphore == NULL) {
        Serial.println("Failed to create semaphore");
        return;
    }

    if (!SPIFFS.begin(true)) {
        Serial.println("SPIFFS init failed!");
        return;
    }
    Serial.println("SPIFFS initialized successfully");

    cleanupSPIFFS();
    
    // --- Initialize I2S for the microphone and amplifier separately ---
    i2sInitMic();
    i2sInitAmp();

    BaseType_t result1 = xTaskCreatePinnedToCore(wifiConnect, "wifi_Connect", 4096, NULL, 2, NULL, 0);
    BaseType_t result2 = xTaskCreatePinnedToCore(buttonTask, "button_Task", 2048, NULL, 1, NULL, 1);
    BaseType_t result3 = xTaskCreatePinnedToCore(recordAndUploadAudio, "record_Upload", 12288, NULL, 3, NULL, 1);
    
    if (result1 != pdPASS || result2 != pdPASS || result3 != pdPASS) {
        Serial.println("Failed to create one or more tasks");
    } else {
        Serial.println("All tasks created successfully");
    }
    
    Serial.println("System ready. Press the button to start recording.");
}

void loop() {
    // With this approach, the main loop can be empty as tasks handle everything.
    vTaskDelay(1);
}

void cleanupSPIFFS() {
    Serial.println("Cleaning up SPIFFS...");
    
    SPIFFS.remove(tempWavFilePath);
    
    Serial.printf("SPIFFS Total: %d bytes\n", SPIFFS.totalBytes());
    Serial.printf("SPIFFS Used: %d bytes\n", SPIFFS.usedBytes());
    Serial.printf("SPIFFS Free: %d bytes\n", SPIFFS.totalBytes() - SPIFFS.usedBytes());
    
    size_t freeSpace = SPIFFS.totalBytes() - SPIFFS.usedBytes();
    if (freeSpace < (FLASH_RECORD_SIZE + 100000)) {
        Serial.println("Low SPIFFS space, formatting...");
        SPIFFS.format();
        Serial.println("SPIFFS formatted");
    }
}

void i2sInitMic() {
    Serial.println("Initializing I2S for microphone...");
    
    i2s_config_t i2s_config = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
        .sample_rate = I2S_SAMPLE_RATE,
        .bits_per_sample = i2s_bits_per_sample_t(I2S_SAMPLE_BITS),
        .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
        .communication_format = (i2s_comm_format_t)(I2S_COMM_FORMAT_I2S | I2S_COMM_FORMAT_I2S_MSB),
        .intr_alloc_flags = 0,  // Default interrupt allocation
        .dma_buf_count = 8,     // More buffers for stability
        .dma_buf_len = 1024,    // Larger DMA buffers
        .use_apll = 1
    };
    
    esp_err_t err = i2s_driver_install(I2S_PORT_MIC, &i2s_config, 0, NULL);
    if (err != ESP_OK) {
        Serial.printf("I2S mic driver install failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    const i2s_pin_config_t pin_config = {
        .bck_io_num = I2S_SCK_MIC,
        .ws_io_num = I2S_WS_MIC,
        .data_out_num = -1, // Not used for a microphone
        .data_in_num = I2S_SD_MIC
    };
    
    err = i2s_set_pin(I2S_PORT_MIC, &pin_config);
    if (err != ESP_OK) {
        Serial.printf("I2S mic set pin failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    Serial.println("I2S microphone initialized successfully");
}

void i2sInitAmp() {
    Serial.println("Initializing I2S for amplifier...");
    
    i2s_config_t i2s_config = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX),
        .sample_rate = I2S_AMP_SAMPLE_RATE,
        .bits_per_sample = i2s_bits_per_sample_t(I2S_AMP_BITS),
        // Changed to mono (only left channel) since MAX98357A is a mono amplifier
        .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,
        .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count = 8,
        .dma_buf_len = I2S_AMP_READ_LEN,
        .use_apll = false,
        .tx_desc_auto_clear = true,
        .fixed_mclk = 0
    };
    
    i2s_pin_config_t pin_config = {
        .bck_io_num = I2S_AMP_BCLK,
        .ws_io_num = I2S_AMP_LRC,
        .data_out_num = I2S_AMP_DOUT,
        .data_in_num = I2S_PIN_NO_CHANGE
    };
    
    esp_err_t err = i2s_driver_install(I2S_AMP_PORT, &i2s_config, 0, NULL);
    if (err != ESP_OK) {
        Serial.printf("I2S amp driver install failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    err = i2s_set_pin(I2S_AMP_PORT, &pin_config);
    if (err != ESP_OK) {
        Serial.printf("I2S amp set pin failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    i2s_zero_dma_buffer(I2S_AMP_PORT);
    Serial.println("I2S amplifier initialized successfully");
}

void i2s_adc_data_scale(uint8_t * d_buff, uint8_t* s_buff, uint32_t len) {
    uint32_t j = 0;
    uint32_t dac_value = 0;
    for (int i = 0; i < len; i += 2) {
        dac_value = ((((uint16_t) (s_buff[i + 1] & 0xf) << 8) | ((s_buff[i + 0]))));
        d_buff[j++] = 0;
        d_buff[j++] = dac_value * 256 / 2048;
    }
}

void createWavHeader(byte *header, int wavSize) {
    // This function creates a valid WAV header for 16-bit mono PCM audio.
    memset(header, 0, 44);
    
    // RIFF Header
    header[0] = 'R'; header[1] = 'I'; header[2] = 'F'; header[3] = 'F';
    
    // File size (total file size - 8 bytes)
    uint32_t fileSize = wavSize + 36;
    header[4] = fileSize & 0xFF;
    header[5] = (fileSize >> 8) & 0xFF;
    header[6] = (fileSize >> 16) & 0xFF;
    header[7] = (fileSize >> 24) & 0xFF;
    
    // WAVE Header
    header[8] = 'W'; header[9] = 'A'; header[10] = 'V'; header[11] = 'E';
    
    // Format chunk marker
    header[12] = 'f'; header[13] = 'm'; header[14] = 't'; header[15] = ' ';
    
    // Length of format data (16 bytes for PCM)
    header[16] = 16; header[17] = 0; header[18] = 0; header[19] = 0;
    
    // Audio format (1 = PCM)
    header[20] = 1; header[21] = 0;
    
    // Number of channels (1 = mono)
    header[22] = 1; header[23] = 0;
    
    // Sample rate (16000 Hz)
    uint32_t sampleRate = I2S_SAMPLE_RATE;
    header[24] = sampleRate & 0xFF;
    header[25] = (sampleRate >> 8) & 0xFF;
    header[26] = (sampleRate >> 16) & 0xFF;
    header[27] = (sampleRate >> 24) & 0xFF;
    
    // Byte rate (sample rate * channels * bits per sample / 8)
    uint32_t byteRate = I2S_SAMPLE_RATE * 1 * 16 / 8;
    header[28] = byteRate & 0xFF;
    header[29] = (byteRate >> 8) & 0xFF;
    header[30] = (byteRate >> 16) & 0xFF;
    header[31] = (byteRate >> 24) & 0xFF;
    
    // Block align (channels * bits per sample / 8)
    uint16_t blockAlign = 1 * 16 / 8;
    header[32] = blockAlign & 0xFF;
    header[33] = (blockAlign >> 8) & 0xFF;
    
    // Bits per sample
    header[34] = 16; header[35] = 0;
    
    // Data chunk marker
    header[36] = 'd'; header[37] = 'a'; header[38] = 't'; header[39] = 'a';
    
    // Data size
    header[40] = wavSize & 0xFF;
    header[41] = (wavSize >> 8) & 0xFF;
    header[42] = (wavSize >> 16) & 0xFF;
    header[43] = (wavSize >> 24) & 0xFF;
    
    Serial.println("WAV header created successfully");
}

void recordAndUploadAudio(void *arg) {
    while (true) {
        if (xSemaphoreTake(recordSemaphore, portMAX_DELAY) == pdTRUE) {
            // Set the busy flag to prevent new recordings
            isSystemBusy = true;
            
            if (!isWIFIConnected) {
                Serial.println("WiFi not connected, skipping recording");
                isSystemBusy = false; // Reset flag
                continue;
            }

            Serial.println("=== Starting 7-second audio recording ===");

            // --- LED ANIMATION: Turn on solid blue for recording ---
            pixel.setPixelColor(0, pixel.Color(0, 0, 255));
            pixel.show();
            
            size_t freeSpace = SPIFFS.totalBytes() - SPIFFS.usedBytes();
            size_t requiredSpace = FLASH_RECORD_SIZE + 1000;
            
            if (freeSpace < requiredSpace) {
                Serial.printf("ERROR: Not enough SPIFFS space. Free: %d, Required: %d\n", freeSpace, requiredSpace);
                cleanupSPIFFS();
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            char *i2s_read_buff = (char *)malloc(I2S_READ_LEN);
            uint8_t *scaled_buff = (uint8_t *)malloc(I2S_READ_LEN);
            
            if (!i2s_read_buff || !scaled_buff) {
                Serial.println("ERROR: Memory allocation failed!");
                if (i2s_read_buff) free(i2s_read_buff);
                if (scaled_buff) free(scaled_buff);
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            SPIFFS.remove(tempWavFilePath);
            
            File tempFile;
            int file_attempts = 0;
            while (file_attempts < 3) {
                tempFile = SPIFFS.open(tempWavFilePath, FILE_WRITE);
                if (tempFile) {
                    break;
                }
                file_attempts++;
                Serial.printf("Failed to create temp file, attempt %d/3\n", file_attempts);
                if (file_attempts < 3) {
                    cleanupSPIFFS();
                    vTaskDelay(100 / portTICK_PERIOD_MS);
                }
            }
            
            if (!tempFile) {
                Serial.println("ERROR: Failed to create temp file after 3 attempts");
                free(i2s_read_buff);
                free(scaled_buff);
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            Serial.println("Temp file created successfully");
            
            byte header[44];
            createWavHeader(header, FLASH_RECORD_SIZE);
            
            size_t headerWritten = tempFile.write(header, 44);
            if (headerWritten != 44) {
                Serial.printf("ERROR: Failed to write complete WAV header, wrote %d/44 bytes\n", headerWritten);
                tempFile.close();
                SPIFFS.remove(tempWavFilePath);
                free(i2s_read_buff);
                free(scaled_buff);
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            Serial.println("Clearing I2S buffers...");
            size_t bytes_read;
            for (int i = 0; i < 20; i++) {
                esp_err_t result = i2s_read(I2S_PORT_MIC, (void *)i2s_read_buff, I2S_READ_LEN, &bytes_read, 50);
                if (result != ESP_OK) {
                    Serial.printf("I2S clear error: %s\n", esp_err_to_name(result));
                }
                vTaskDelay(10 / portTICK_PERIOD_MS);
            }
            
            Serial.println("*** Starting Audio Recording ***");
            
            uint32_t start_time = millis();
            uint32_t target_duration = RECORD_TIME * 1000;
            
            while ((millis() - start_time) < target_duration) {
                esp_err_t result = i2s_read(I2S_PORT_MIC, (void *)i2s_read_buff, I2S_READ_LEN, &bytes_read, 100);
                
                if (result == ESP_OK && bytes_read > 0) {
                    // I2S_ADC_DAC mode produces 12-bit audio. The i2s_adc_data_scale function
                    // converts this to a proper 16-bit PCM format for the WAV file.
                    i2s_adc_data_scale(scaled_buff, (uint8_t *)i2s_read_buff, bytes_read);
                    
                    size_t written = tempFile.write(scaled_buff, bytes_read);
                    if (written != bytes_read) {
                        Serial.printf("Write error: wrote %d/%d bytes\n", written, bytes_read);
                    }
                } else {
                    if (result != ESP_OK) {
                        Serial.printf("I2S read error: %s\n", esp_err_to_name(result));
                    }
                    vTaskDelay(2 / portTICK_PERIOD_MS);
                }
                
                vTaskDelay(1);
            }
            
            tempFile.flush();
            tempFile.close();
            
            uint32_t actual_duration = millis() - start_time;
            Serial.printf("*** Recording Complete ***\n");
            Serial.printf("Duration: %dms (Target: %dms)\n", actual_duration, target_duration);

            // --- LED ANIMATION: Turn off LED when recording stops ---
            turn_led_off();
            
            File verifyFile = SPIFFS.open(tempWavFilePath, FILE_READ);
            if (!verifyFile) {
                Serial.println("ERROR: Temp file not found after recording");
                free(i2s_read_buff);
                free(scaled_buff);
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            size_t fileSize = verifyFile.size();
            verifyFile.close();
            
            Serial.printf("File size: %d bytes\n", fileSize);
            
            size_t minimum_size = 44 + (I2S_SAMPLE_RATE * 2 * 1);
            if (fileSize < minimum_size) {
                Serial.printf("ERROR: File too small (%d bytes), need at least %d bytes\n", fileSize, minimum_size);
                Serial.println("Possible I2S microphone connection issue!");
                SPIFFS.remove(tempWavFilePath);
                free(i2s_read_buff);
                free(scaled_buff);
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            Serial.println("File size acceptable - proceeding with upload");
            
            WiFiClientSecure client;
            HTTPClient http;
            String fullUploadUrl = String(serverUrl) + "/api/v1" + "/voice_upload/voice_upload?conci_id=" + String(conci_id);
            client.setInsecure();
            http.begin(client, fullUploadUrl);
            http.addHeader("Content-Type", "audio/wav");
            http.addHeader("User-Agent", "ESP32-AudioUploader/1.0");
            http.setTimeout(45000);
            
            File uploadFile = SPIFFS.open(tempWavFilePath, FILE_READ);
            if (!uploadFile) {
                Serial.println("ERROR: Failed to open temp file for upload");
                free(i2s_read_buff);
                free(scaled_buff);
                http.end();
                isSystemBusy = false; // Reset flag
                continue;
            }
            
            Serial.printf("Uploading %d bytes to server...\n", uploadFile.size());
            uint32_t upload_start = millis();
            
            int httpResponseCode = http.sendRequest("POST", &uploadFile, uploadFile.size());
            
            uint32_t upload_time = millis() - upload_start;
            Serial.printf("Upload completed in %dms\n", upload_time);
            Serial.printf("HTTP Response Code: %d\n", httpResponseCode);
            
            if (httpResponseCode == 200) {
                String response = http.getString();
                Serial.println("==================== Server Response ====================");
                Serial.println(response);

                StaticJsonDocument<2048> doc;
                DeserializationError error = deserializeJson(doc, response);

                if (!error) {
                    const char* transcribed_text = doc["transcribed_text"];
                    const char* chat_response = doc["chat_response"];
                    const char* tts_audio_url = doc["tts_audio_url"];

                    Serial.println("----------------------------------------------------------");
                    Serial.printf("Transcribed: %s\n", transcribed_text ? transcribed_text : "N/A");
                    Serial.println("----------------------------------------------------------");
                    Serial.printf("AI Response: %s\n", chat_response ? chat_response : "N/A");
                    Serial.println("----------------------------------------------------------");
                    
                    if (tts_audio_url) {
                        Serial.println("Playing audio response from server...");
                        String fullAudioUrl = String(serverUrl) + "/api/v1" + String(tts_audio_url);
                        Serial.printf("Audio URL: %s\n", fullAudioUrl.c_str());
                        
                        playWavFromUrl(fullAudioUrl.c_str());
                        
                        Serial.println("Audio playback finished.");
                    } else {
                        Serial.println("No audio URL found in server response.");
                    }
                    
                } else {
                    Serial.printf("JSON Parse Error: %s\n", error.f_str());
                }
            } else if (httpResponseCode > 0) {
                Serial.printf("HTTP Error: %d - %s\n", httpResponseCode, http.errorToString(httpResponseCode).c_str());
                String errorResponse = http.getString();
                if (errorResponse.length() > 0) {
                    Serial.println("Error details: " + errorResponse);
                }
            } else {
                Serial.println("Network error occurred:");
                if (httpResponseCode == -1) {
                    Serial.println("- Connection failed (check WiFi/server URL)");
                } else if (httpResponseCode == -11) {
                    Serial.println("- Timeout occurred (server too slow)");
                } else {
                    Serial.printf("- HTTP Client error code: %d\n", httpResponseCode);
                }
                Serial.println("- Check ngrok tunnel is active");
                Serial.println("- Verify server is running");
            }
            
            uploadFile.close();
            SPIFFS.remove(tempWavFilePath);
            http.end();

            free(i2s_read_buff);
            free(scaled_buff);
            
            uint32_t total_time = millis() - upload_start;
            Serial.printf("Total operation time: %dms\n", total_time);
            Serial.println("=== Ready for next recording ===\n");

            // Reset the busy flag after all operations are complete
            isSystemBusy = false;
        }
        
        vTaskDelay(100 / portTICK_PERIOD_MS);
    }
}

void playWavFromUrl(const char* url) {
    WiFiClientSecure client;
    client.setInsecure();
    HTTPClient http;
    http.begin(client, url);

    int httpCode = http.GET();
    if (httpCode == HTTP_CODE_OK) {
        WiFiClient *stream = http.getStreamPtr();
        
        // Read Content-Length to determine total file size
        int totalBytes = http.getSize();
        if (totalBytes <= 0) {
            Serial.println("Error: Cannot get content length from server.");
            http.end();
            return;
        }

        Serial.printf("Downloading audio file of size: %d bytes\n", totalBytes);

        // --- LED ANIMATION: Start green random blinking for playback ---
        unsigned long lastMillis = 0;
        unsigned int blinkDelay = 100;
        bool ledOn = false;
        
        uint8_t buffer[I2S_AMP_READ_LEN];
        size_t bytesRead;
        size_t totalBytesRead = 0;

        // Skip the 44-byte WAV header first
        if (totalBytes > 44) {
            stream->readBytes(buffer, 44);
            totalBytesRead += 44;
            Serial.println("WAV header skipped successfully.");
        } else {
            Serial.println("Error: File is too small to be a valid WAV.");
            http.end();
            return;
        }

        Serial.println("Starting audio playback...");
        while (totalBytesRead < totalBytes) {
            size_t availableBytes = stream->available();
            if (availableBytes > 0) {
                size_t toRead = min(availableBytes, sizeof(buffer));
                bytesRead = stream->read(buffer, toRead);
                if (bytesRead > 0) {
                    size_t bytesWritten;
                    i2s_write(I2S_AMP_PORT, buffer, bytesRead, &bytesWritten, portMAX_DELAY);
                    totalBytesRead += bytesRead;
                }
            }

            // Non-blocking LED animation logic
            if (millis() - lastMillis > blinkDelay) {
              if (ledOn) {
                pixel.setPixelColor(0, pixel.Color(0, 0, 0)); // Turn off
                ledOn = false;
              } else {
                uint8_t brightness = random(50, 255);
                pixel.setPixelColor(0, pixel.Color(0, brightness, 0)); // Turn on with random brightness
                ledOn = true;
              }
              pixel.show();
              lastMillis = millis();
              blinkDelay = random(50, 200); // Random delay for next blink
            }
            
            vTaskDelay(1); // Small delay to yield to other tasks
        }
        
        // --- LED ANIMATION: Turn off LED after playback ---
        turn_led_off();
        
    } else {
        Serial.printf("HTTP GET failed for audio, error: %s\n", http.errorToString(httpCode).c_str());
    }
    http.end();
}

// --- New button task for triggering recording ---
void buttonTask(void *pvParameters) {
    bool lastButtonState = HIGH;
    bool currentButtonState;
    unsigned long lastDebounceTime = 0;
    const unsigned long debounceDelay = 50;
    
    while (true) {
        currentButtonState = digitalRead(BUTTON_PIN);
        
        if (currentButtonState != lastButtonState) {
            lastDebounceTime = millis();
        }
        
        if ((millis() - lastDebounceTime) > debounceDelay) {
            if (currentButtonState == LOW) { // Button is pressed
                if (!isSystemBusy) { // Only trigger if the system is not busy
                    Serial.println(">>> Button pressed - initiating recording <<<");
                    xSemaphoreGive(recordSemaphore);
                    isSystemBusy = true; // Immediately set busy flag
                } else {
                    Serial.println("System is busy, ignoring button press.");
                }
            }
        }
        
        lastButtonState = currentButtonState;
        vTaskDelay(10 / portTICK_PERIOD_MS);
    }
}

void wifiConnect(void *pvParameters) {
    isWIFIConnected = false;
    
    // --- LED ANIMATION: Start yellow blinking for connecting ---
    unsigned long lastMillis = 0;
    bool ledState = false;
    
    WiFi.begin(ssid, password);
    Serial.print("Connecting to WiFi");
    
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 60) {
        vTaskDelay(500 / portTICK_PERIOD_MS);
        Serial.print(".");

        if (millis() - lastMillis > 500) {
            if (ledState) {
                pixel.setPixelColor(0, pixel.Color(50, 50, 0)); // Dim yellow
            } else {
                pixel.setPixelColor(0, pixel.Color(0, 0, 0)); // Off
            }
            pixel.show();
            ledState = !ledState;
            lastMillis = millis();
        }

        attempts++;
    }
    
    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\nWiFi connected successfully!");
        turn_led_off(); // Turn off LED once connected
        Serial.printf("IP Address: %s\n", WiFi.localIP().toString().c_str());
        Serial.printf("Signal Strength: %d dBm\n", WiFi.RSSI());
        Serial.printf("Free Heap: %d bytes\n", ESP.getFreeHeap());
        isWIFIConnected = true;
    } else {
        Serial.println("\nWiFi connection failed. Restarting...");
        turn_led_off();
        ESP.restart();
    }
    
    while (true) {
        if (WiFi.status() != WL_CONNECTED) {
            Serial.println("WiFi disconnected, attempting reconnection...");
            isWIFIConnected = false;
            WiFi.reconnect();
            int reconnect_attempts = 20;
            while (WiFi.status() != WL_CONNECTED && reconnect_attempts > 0) {
                vTaskDelay(500 / portTICK_PERIOD_MS);
                reconnect_attempts--;
            }
            if (WiFi.status() == WL_CONNECTED) {
                Serial.println("WiFi reconnected!");
                isWIFIConnected = true;
            } else {
                Serial.println("WiFi reconnection failed, restarting...");
                ESP.restart();
            }
        }
        vTaskDelay(5000 / portTICK_PERIOD_MS);
    }
}


// --- New NeoPixel Animation Functions ---

// Turns off the LED and updates the pixel.
void turn_led_off() {
  pixel.setPixelColor(0, pixel.Color(0, 0, 0));
  pixel.show();
}