#include <driver/i2s.h>
#include <SPIFFS.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

#define I2S_WS 15
#define I2S_SD 13
#define I2S_SCK 2
#define I2S_PORT I2S_NUM_0
#define I2S_SAMPLE_RATE (16000)
#define I2S_SAMPLE_BITS (16)
#define I2S_READ_LEN (1024)  // Smaller chunks for better consistency
#define RECORD_TIME (5)  // Exactly 5 seconds
#define I2S_CHANNEL_NUM (1)
#define FLASH_RECORD_SIZE (I2S_CHANNEL_NUM * I2S_SAMPLE_RATE * I2S_SAMPLE_BITS / 8 * RECORD_TIME)

bool isWIFIConnected;
SemaphoreHandle_t recordSemaphore;

// Network credentials and server info
const char *ssid = "Jeet";
const char *password = "sfvn1587";
const char *serverUrl = "https://ef7ab67679de.ngrok-free.app/api/v1/voice_upload/voice_upload";
const char *conci_id = "001";

// Function prototypes
void i2sInit();
void recordAndUploadAudio(void *arg);
void serialMonitorTask(void *pvParameters);
void i2s_adc_data_scale(uint8_t * d_buff, uint8_t* s_buff, uint32_t len);
void createWavHeader(byte *header, int wavSize);
void wifiConnect(void *pvParameters);
void cleanupSPIFFS();

void setup() {
    Serial.begin(115200);
    delay(2000);  // Longer delay for proper initialization
    
    Serial.println("ESP32 Voice Recorder Starting...");
    Serial.printf("Target recording size: %d bytes\n", FLASH_RECORD_SIZE);
    
    // Create binary semaphore
    recordSemaphore = xSemaphoreCreateBinary();
    if (recordSemaphore == NULL) {
        Serial.println("Failed to create semaphore");
        return;
    }

    // Initialize SPIFFS with format if needed
    if (!SPIFFS.begin(true)) {
        Serial.println("SPIFFS init failed!");
        return;
    }
    Serial.println("SPIFFS initialized successfully");
    
    // Clean up any old files
    cleanupSPIFFS();
    
    i2sInit();

    // Create tasks with proper error handling
    BaseType_t result1 = xTaskCreatePinnedToCore(wifiConnect, "wifi_Connect", 4096, NULL, 2, NULL, 0);
    BaseType_t result2 = xTaskCreatePinnedToCore(serialMonitorTask, "serial_Monitor_Task", 2048, NULL, 1, NULL, 1);
    BaseType_t result3 = xTaskCreatePinnedToCore(recordAndUploadAudio, "record_Upload", 12288, NULL, 3, NULL, 1);
    
    if (result1 != pdPASS || result2 != pdPASS || result3 != pdPASS) {
        Serial.println("Failed to create one or more tasks");
    } else {
        Serial.println("All tasks created successfully");
    }
    
    Serial.println("System ready. Type 'record' to start recording.");
}

void loop() {
    vTaskDelay(1000 / portTICK_PERIOD_MS);
}

void cleanupSPIFFS() {
    Serial.println("Cleaning up SPIFFS...");
    
    // Remove any old temp files
    SPIFFS.remove("/temp_audio.wav");
    SPIFFS.remove("/recording.wav");
    
    // Show SPIFFS info
    Serial.printf("SPIFFS Total: %d bytes\n", SPIFFS.totalBytes());
    Serial.printf("SPIFFS Used: %d bytes\n", SPIFFS.usedBytes());
    Serial.printf("SPIFFS Free: %d bytes\n", SPIFFS.totalBytes() - SPIFFS.usedBytes());
    
    // If very low space, format SPIFFS
    size_t freeSpace = SPIFFS.totalBytes() - SPIFFS.usedBytes();
    if (freeSpace < 100000) {  // Less than 100KB free
        Serial.println("Low SPIFFS space, formatting...");
        SPIFFS.format();
        Serial.println("SPIFFS formatted");
    }
}

void i2sInit() {
    Serial.println("Initializing I2S...");
    
    i2s_config_t i2s_config = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
        .sample_rate = I2S_SAMPLE_RATE,
        .bits_per_sample = i2s_bits_per_sample_t(I2S_SAMPLE_BITS),
        .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,
        .communication_format = i2s_comm_format_t(I2S_COMM_FORMAT_I2S | I2S_COMM_FORMAT_I2S_MSB),
        .intr_alloc_flags = 0,  // Default interrupt allocation
        .dma_buf_count = 8,     // More buffers for stability
        .dma_buf_len = 1024,    // Larger DMA buffers
        .use_apll = 1
    };
    
    esp_err_t err = i2s_driver_install(I2S_PORT, &i2s_config, 0, NULL);
    if (err != ESP_OK) {
        Serial.printf("I2S driver install failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    const i2s_pin_config_t pin_config = {
        .bck_io_num = I2S_SCK,
        .ws_io_num = I2S_WS,
        .data_out_num = -1,
        .data_in_num = I2S_SD
    };
    
    err = i2s_set_pin(I2S_PORT, &pin_config);
    if (err != ESP_OK) {
        Serial.printf("I2S set pin failed: %s\n", esp_err_to_name(err));
        return;
    }
    
    // Test I2S by reading some data
    char test_buffer[1024];
    size_t bytes_read;
    err = i2s_read(I2S_PORT, test_buffer, sizeof(test_buffer), &bytes_read, 1000);
    if (err == ESP_OK && bytes_read > 0) {
        Serial.printf("I2S test successful - read %d bytes\n", bytes_read);
    } else {
        Serial.printf("I2S test failed: %s, bytes_read: %d\n", esp_err_to_name(err), bytes_read);
    }
    
    Serial.println("I2S initialized successfully");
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
    // Clear header first
    memset(header, 0, 44);
    
    // RIFF Header
    header[0] = 'R'; header[1] = 'I'; header[2] = 'F'; header[3] = 'F';
    
    // File size (total file size - 8 bytes)
    uint32_t fileSize = wavSize + 36;  // 44 - 8 = 36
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
    
    Serial.println("WAV header created with proper PCM format");
}

void recordAndUploadAudio(void *arg) {
    while (true) {
        // Wait for recording command
        if (xSemaphoreTake(recordSemaphore, portMAX_DELAY) == pdTRUE) {
            if (!isWIFIConnected) {
                Serial.println("WiFi not connected, skipping recording");
                continue;
            }

            Serial.println("=== Starting 5-second audio recording ===");
            
            // Check SPIFFS space before recording
            size_t freeSpace = SPIFFS.totalBytes() - SPIFFS.usedBytes();
            size_t requiredSpace = FLASH_RECORD_SIZE + 1000; // Add some buffer
            
            if (freeSpace < requiredSpace) {
                Serial.printf("ERROR: Not enough SPIFFS space. Free: %d, Required: %d\n", freeSpace, requiredSpace);
                Serial.println("Cleaning up SPIFFS...");
                cleanupSPIFFS();
                continue;
            }
            
            // Memory allocation with error checking
            char *i2s_read_buff = (char *)malloc(I2S_READ_LEN);
            uint8_t *scaled_buff = (uint8_t *)malloc(I2S_READ_LEN);
            
            if (!i2s_read_buff || !scaled_buff) {
                Serial.println("ERROR: Memory allocation failed!");
                if (i2s_read_buff) free(i2s_read_buff);
                if (scaled_buff) free(scaled_buff);
                continue;
            }
            
            // Clean up any existing temp file
            SPIFFS.remove("/temp_audio.wav");
            
            // Create temporary file for recording with retry
            File tempFile;
            int file_attempts = 0;
            while (file_attempts < 3) {
                tempFile = SPIFFS.open("/temp_audio.wav", FILE_WRITE);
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
                continue;
            }
            
            Serial.println("Temp file created successfully");
            
            // Create and write proper WAV header
            byte header[44];
            createWavHeader(header, FLASH_RECORD_SIZE);
            
            size_t headerWritten = tempFile.write(header, 44);
            if (headerWritten != 44) {
                Serial.printf("ERROR: Failed to write complete WAV header, wrote %d/44 bytes\n", headerWritten);
                tempFile.close();
                SPIFFS.remove("/temp_audio.wav");
                free(i2s_read_buff);
                free(scaled_buff);
                continue;
            }
            
            // Clear I2S buffer thoroughly
            Serial.println("Clearing I2S buffers...");
            size_t bytes_read;
            for (int i = 0; i < 20; i++) {
                esp_err_t result = i2s_read(I2S_PORT, (void *)i2s_read_buff, I2S_READ_LEN, &bytes_read, 50);
                if (result != ESP_OK) {
                    Serial.printf("I2S clear error: %s\n", esp_err_to_name(result));
                }
                vTaskDelay(10 / portTICK_PERIOD_MS);
            }
            
            Serial.println("*** Starting Audio Recording ***");
            
            // Calculate exact timing for 5 seconds
            uint32_t start_time = millis();
            uint32_t target_duration = RECORD_TIME * 1000; // 5000ms
            uint32_t total_audio_bytes = 0;
            uint32_t successful_reads = 0;
            uint32_t failed_reads = 0;
            
            // Record for exactly 5 seconds with improved timing
            while ((millis() - start_time) < target_duration) {
                // Read audio data with longer timeout
                esp_err_t result = i2s_read(I2S_PORT, (void *)i2s_read_buff, I2S_READ_LEN, &bytes_read, 100);
                
                if (result == ESP_OK && bytes_read > 0) {
                    // Scale the audio data properly
                    i2s_adc_data_scale(scaled_buff, (uint8_t *)i2s_read_buff, bytes_read);
                    
                    // Write to temp file with verification
                    size_t written = tempFile.write(scaled_buff, bytes_read);
                    if (written == bytes_read) {
                        total_audio_bytes += bytes_read;
                        successful_reads++;
                    } else {
                        Serial.printf("Write error: wrote %d/%d bytes\n", written, bytes_read);
                        failed_reads++;
                    }
                } else {
                    failed_reads++;
                    if (result != ESP_OK) {
                        Serial.printf("I2S read error: %s\n", esp_err_to_name(result));
                    }
                    // Small delay to prevent overwhelming the I2S
                    vTaskDelay(2 / portTICK_PERIOD_MS);
                }
                
                // Print progress every 1000ms
                uint32_t elapsed = millis() - start_time;
                if (elapsed % 1000 < 20) {
                    float progress = (float)elapsed / target_duration * 100.0;
                    Serial.printf("Recording: %.1f%% (Time: %dms, Bytes: %d, Reads: %d/%d)\n", 
                                progress, elapsed, total_audio_bytes, successful_reads, successful_reads + failed_reads);
                }
                
                // Yield to other tasks briefly
                vTaskDelay(1);
            }
            
            // Ensure file is properly closed and synced
            tempFile.flush();
            tempFile.close();
            
            uint32_t actual_duration = millis() - start_time;
            Serial.printf("*** Recording Complete ***\n");
            Serial.printf("Duration: %dms (Target: %dms)\n", actual_duration, target_duration);
            Serial.printf("Audio bytes recorded: %d (Expected: ~%d)\n", total_audio_bytes, FLASH_RECORD_SIZE);
            Serial.printf("Successful/Failed reads: %d/%d\n", successful_reads, failed_reads);
            
            // Verify file exists and has reasonable size
            File verifyFile = SPIFFS.open("/temp_audio.wav", FILE_READ);
            if (!verifyFile) {
                Serial.println("ERROR: Temp file not found after recording");
                free(i2s_read_buff);
                free(scaled_buff);
                continue;
            }
            
            size_t fileSize = verifyFile.size();
            verifyFile.close();
            
            Serial.printf("File size: %d bytes\n", fileSize);
            
            // Check if we have enough audio data (at least 1 second worth + header)
            size_t minimum_size = 44 + (I2S_SAMPLE_RATE * 2 * 1); // Header + 1 second of 16-bit mono audio
            if (fileSize < minimum_size) {
                Serial.printf("ERROR: File too small (%d bytes), need at least %d bytes\n", fileSize, minimum_size);
                Serial.println("Possible I2S microphone connection issue!");
                SPIFFS.remove("/temp_audio.wav");
                free(i2s_read_buff);
                free(scaled_buff);
                continue;
            }
            
            // Verify the WAV header integrity
            File headerCheckFile = SPIFFS.open("/temp_audio.wav", FILE_READ);
            if (headerCheckFile) {
                byte checkHeader[44];
                size_t headerRead = headerCheckFile.read(checkHeader, 44);
                headerCheckFile.close();
                
                if (headerRead == 44 && 
                    checkHeader[0] == 'R' && checkHeader[1] == 'I' && checkHeader[2] == 'F' && checkHeader[3] == 'F' &&
                    checkHeader[8] == 'W' && checkHeader[9] == 'A' && checkHeader[10] == 'V' && checkHeader[11] == 'E') {
                    Serial.println("WAV header verified successfully");
                } else {
                    Serial.println("ERROR: WAV header corruption detected");
                    SPIFFS.remove("/temp_audio.wav");
                    free(i2s_read_buff);
                    free(scaled_buff);
                    continue;
                }
            }
            
            Serial.println("File size acceptable - proceeding with upload");
            
            // Setup HTTP client with better error handling
            HTTPClient http;
            String fullUrl = String(serverUrl) + "?conci_id=" + String(conci_id);
            
            // Configure HTTP client for HTTPS
            http.begin(fullUrl);
            http.addHeader("Content-Type", "audio/wav");
            http.addHeader("User-Agent", "ESP32-AudioUploader/1.0");
            http.setTimeout(45000);  // 45 second timeout
            http.setFollowRedirects(HTTPC_STRICT_FOLLOW_REDIRECTS);
            
            // Upload the file
            File uploadFile = SPIFFS.open("/temp_audio.wav", FILE_READ);
            if (!uploadFile) {
                Serial.println("ERROR: Failed to open temp file for upload");
                free(i2s_read_buff);
                free(scaled_buff);
                http.end();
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

                // Parse JSON response
                StaticJsonDocument<2048> doc;
                DeserializationError error = deserializeJson(doc, response);

                if (!error) {
                    const char* transcribed_text = doc["transcribed_text"];
                    const char* chat_response = doc["chat_response"];

                    Serial.println("----------------------------------------------------------");
                    Serial.printf("Transcribed: %s\n", transcribed_text ? transcribed_text : "N/A");
                    Serial.println("----------------------------------------------------------");
                    Serial.printf("AI Response: %s\n", chat_response ? chat_response : "N/A");
                    Serial.println("----------------------------------------------------------");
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
            
            // Cleanup
            uploadFile.close();
            SPIFFS.remove("/temp_audio.wav");
            free(i2s_read_buff);
            free(scaled_buff);
            http.end();
            
            uint32_t total_time = millis() - start_time;
            Serial.printf("Total operation time: %dms\n", total_time);
            Serial.println("=== Ready for next recording ===\n");
        }
        
        // Small delay before checking semaphore again
        vTaskDelay(100 / portTICK_PERIOD_MS);
    }
}

void serialMonitorTask(void *pvParameters) {
    String input;
    while (true) {
        if (Serial.available() > 0) {
            input = Serial.readStringUntil('\n');
            input.trim();
            
            if (input.equalsIgnoreCase("record")) {
                Serial.println(">>> Command 'record' received <<<");
                
                // Check if semaphore is available (not stuck)
                if (uxSemaphoreGetCount(recordSemaphore) == 0) {
                    Serial.println("Starting new recording...");
                    xSemaphoreGive(recordSemaphore);
                } else {
                    Serial.println("Recording already in progress or semaphore stuck");
                }
                
            } else if (input.equalsIgnoreCase("status")) {
                Serial.printf("WiFi: %s\n", isWIFIConnected ? "Connected" : "Disconnected");
                if (isWIFIConnected) {
                    Serial.printf("IP Address: %s\n", WiFi.localIP().toString().c_str());
                    Serial.printf("Signal Strength: %d dBm\n", WiFi.RSSI());
                }
                Serial.printf("Free Heap: %d bytes\n", ESP.getFreeHeap());
                Serial.printf("Semaphore Count: %d\n", uxSemaphoreGetCount(recordSemaphore));
                
                // Show SPIFFS info
                Serial.printf("SPIFFS Total: %d bytes\n", SPIFFS.totalBytes());
                Serial.printf("SPIFFS Used: %d bytes\n", SPIFFS.usedBytes());
                Serial.printf("SPIFFS Free: %d bytes\n", SPIFFS.totalBytes() - SPIFFS.usedBytes());
                
                // Test I2S
                Serial.println("Testing I2S...");
                char test_buffer[1024];
                size_t bytes_read;
                esp_err_t result = i2s_read(I2S_PORT, test_buffer, sizeof(test_buffer), &bytes_read, 1000);
                Serial.printf("I2S test: %s, bytes_read: %d\n", esp_err_to_name(result), bytes_read);
                
            } else if (input.equalsIgnoreCase("test")) {
                Serial.println("Testing microphone for 2 seconds...");
                char *test_buff = (char *)malloc(1024);
                if (test_buff) {
                    size_t total_bytes = 0;
                    uint32_t start = millis();
                    while ((millis() - start) < 2000) {
                        size_t bytes_read;
                        esp_err_t result = i2s_read(I2S_PORT, test_buff, 1024, &bytes_read, 100);
                        if (result == ESP_OK) {
                            total_bytes += bytes_read;
                        }
                        vTaskDelay(10);
                    }
                    Serial.printf("Microphone test: %d bytes in 2 seconds\n", total_bytes);
                    free(test_buff);
                } else {
                    Serial.println("Failed to allocate test buffer");
                }
                
            } else if (input.equalsIgnoreCase("clean")) {
                Serial.println("Cleaning SPIFFS...");
                cleanupSPIFFS();
                
            } else if (input.equalsIgnoreCase("format")) {
                Serial.println("Formatting SPIFFS...");
                SPIFFS.format();
                Serial.println("SPIFFS formatted");
                
            } else if (input.equalsIgnoreCase("reset")) {
                Serial.println("Resetting system...");
                ESP.restart();
            } else if (input.length() > 0) {
                Serial.println("Available commands: record, status, test, clean, format, reset");
            }
        }
        vTaskDelay(100 / portTICK_PERIOD_MS);
    }
}

void wifiConnect(void *pvParameters) {
    isWIFIConnected = false;
    WiFi.begin(ssid, password);
    Serial.print("Connecting to WiFi");
    
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 60) {
        vTaskDelay(500 / portTICK_PERIOD_MS);
        Serial.print(".");
        attempts++;
    }
    
    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\nWiFi connected successfully!");
        Serial.printf("IP Address: %s\n", WiFi.localIP().toString().c_str());
        Serial.printf("Signal Strength: %d dBm\n", WiFi.RSSI());
        Serial.printf("Free Heap: %d bytes\n", ESP.getFreeHeap());
        isWIFIConnected = true;
    } else {
        Serial.println("\nWiFi connection failed. Restarting...");
        ESP.restart();
    }
    
    // Monitor WiFi connection
    while (true) {
        if (WiFi.status() != WL_CONNECTED) {
            Serial.println("WiFi disconnected, attempting reconnection...");
            isWIFIConnected = false;
            WiFi.reconnect();
            
            int reconnect_attempts = 0;
            while (WiFi.status() != WL_CONNECTED && reconnect_attempts < 20) {
                vTaskDelay(500 / portTICK_PERIOD_MS);
                reconnect_attempts++;
            }
            
            if (WiFi.status() == WL_CONNECTED) {
                Serial.println("WiFi reconnected!");
                isWIFIConnected = true;
            } else {
                Serial.println("WiFi reconnection failed, restarting...");
                ESP.restart();
            }
        }
        vTaskDelay(5000 / portTICK_PERIOD_MS);  // Check every 5 seconds
    }
}