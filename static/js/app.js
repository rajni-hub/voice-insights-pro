// WebSocket connection
const socket = io();

// UI Elements
const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const statusDot = document.getElementById("statusDot");
const statusText = document.getElementById("statusText");
const transcriptDisplay = document.getElementById("transcriptDisplay");
const sentimentLabel = document.getElementById("sentimentLabel");
const sentimentValue = document.getElementById("sentimentValue");
const sentimentBar = document.getElementById("sentimentBar");
const intentLabel = document.getElementById("intentLabel");
const intentValue = document.getElementById("intentValue");
const intentBar = document.getElementById("intentBar");
const emotionLabel = document.getElementById("emotionLabel");
const emotionValue = document.getElementById("emotionValue");
const emotionBar = document.getElementById("emotionBar");

// Audio recording variables
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let audioContext = null;
let stream = null;

// History data
let sentimentHistory = [];
let intentHistory = [];
let emotionHistory = [];
let transcriptHistory = [];
let analysisEntries = [];

// Chart instances
let sentimentChart = null;
let intentChart = null;
let emotionChart = null;
let emotionHeatmap = null;

// Socket event handlers
socket.on("connect", () => {
  console.log("Connected to server");
  updateStatus("ready", "Connected");
  // Ensure recordings are loaded when socket connects
  fetchRecordings();
});

socket.on("disconnect", () => {
  console.log("Disconnected from server");
  updateStatus("ready", "Disconnected");
});

socket.on("status", (data) => {
  console.log("Status:", data);
  if (data.status === "recording") {
    updateStatus("recording", "Recording...");
  } else if (data.status === "stopped") {
    updateStatus("ready", "Stopped");
    // Don't call stopRecording() here as it will cause duplicate events
    // Just update the UI state
  }
});

socket.on("transcript_update", (data) => {
  updateTranscript(data.full_transcript || data.text);
  if (data.sentiment) updateSentiment(data.sentiment);
  if (data.intent) updateIntent(data.intent);
  if (data.emotion) updateEmotion(data.emotion);

  // Always update history when we have sentiment and intent
  // Emotion can be optional but should be included if available
  if (data.sentiment && data.intent) {
    updateHistory(data.sentiment, data.intent, data.emotion || null);
  }
});

socket.on("emotion_update", (data) => {
  if (data.emotion) {
    // Convert to uppercase for consistency
    const emotionUpper = data.emotion.toUpperCase();
    const emotionData = {
      emotion: emotionUpper,
      confidence: data.emotion_confidence || data.confidence || 0.5,
      time_since_start: data.timestamp || data.time_since_start || 0,
    };
    updateEmotion(emotionData);
    updateEmotionHeatmap(emotionData);

    // Also add to emotion history if not already in transcript_update
    if (
      emotionHistory.length === 0 ||
      emotionHistory[emotionHistory.length - 1].emotion !== emotionUpper
    ) {
      emotionHistory.push({
        emotion: emotionUpper,
        score: emotionData.confidence,
        confidence: emotionData.confidence,
        timestamp: Date.now(),
      });
      // Keep only last 50 entries
      if (emotionHistory.length > 50) {
        emotionHistory.shift();
      }
      updateEmotionChart();
    }
  }
});

socket.on("partial_transcript", (data) => {
  updateTranscript(data.text, true);
});

socket.on("final_analysis", (data) => {
  updateTranscript(data.full_transcript || data.transcript);
  if (data.sentiment) updateSentiment(data.sentiment);
  if (data.intent) updateIntent(data.intent);
  if (data.emotion) updateEmotion(data.emotion);

  // Update charts with final history if available
  if (data.history) {
    if (data.history.sentiment && data.history.sentiment.length > 0) {
      sentimentHistory = data.history.sentiment.map((h) => ({
        sentiment: h.sentiment,
        score: h.score || h.confidence || 0,
        timestamp: h.timestamp || Date.now(),
      }));
      updateSentimentChart();
    }
    if (data.history.intent && data.history.intent.length > 0) {
      intentHistory = data.history.intent.map((h) => ({
        intent: h.intent,
        score: h.score || h.confidence || 0,
        timestamp: h.timestamp || Date.now(),
      }));
      updateIntentChart();
    }
    if (data.history.emotion && data.history.emotion.length > 0) {
      emotionHistory = data.history.emotion.map((h) => ({
        emotion: h.emotion,
        score: h.score || h.confidence || 0,
        timestamp: h.timestamp || Date.now(),
        time_since_start: h.time_since_start || 0,
      }));
      updateEmotionChart();
      // Update heatmap with all emotion entries
      data.history.emotion.forEach((e) => {
        updateEmotionHeatmap({
          emotion: e.emotion,
          confidence: e.score || e.confidence || 0,
          time_since_start: e.time_since_start || 0,
        });
      });
    }
  }
});

socket.on("recordings_updated", (data) => {
  if (data.recordings && Array.isArray(data.recordings)) {
    // Sort by ID descending to show newest first
    const sortedRecordings = [...data.recordings].sort(
      (a, b) => (b.id || 0) - (a.id || 0)
    );
    displayRecordings(sortedRecordings);
  }
});

socket.on("analysis_complete", (data) => {
  console.log("Analysis complete:", data);
  updateTranscript(data.transcript);
  updateSentiment(data.sentiment);
  updateIntent(data.intent);
});

socket.on("error", (data) => {
  console.error("Error:", data);
  alert("Error: " + data.message);
});

// Button event listeners
startBtn.addEventListener("click", startRecording);
stopBtn.addEventListener("click", stopRecording);

// Clear charts when starting new recording
function clearChartsForNewRecording() {
  // Don't clear completely, but prepare for new data
  // Charts will update with new data as it comes in
}

// Start recording
async function startRecording() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        sampleRate: 16000,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
      },
    });
    audioContext = new (window.AudioContext || window.webkitAudioContext)({
      sampleRate: 16000,
    });

    const source = audioContext.createMediaStreamSource(stream);
    const processor = audioContext.createScriptProcessor(4096, 1, 1);

    processor.onaudioprocess = (e) => {
      if (!isRecording) return;

      const inputData = e.inputBuffer.getChannelData(0);
      const int16Data = new Int16Array(inputData.length);

      for (let i = 0; i < inputData.length; i++) {
        int16Data[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
      }

      // Convert Int16Array to base64
      const buffer = new ArrayBuffer(int16Data.length * 2);
      const view = new DataView(buffer);
      for (let i = 0; i < int16Data.length; i++) {
        view.setInt16(i * 2, int16Data[i], true); // little-endian
      }
      const base64Audio = btoa(
        String.fromCharCode.apply(null, new Uint8Array(buffer))
      );
      socket.emit("audio_data", { audio: base64Audio });
    };

    source.connect(processor);
    processor.connect(audioContext.destination);

    isRecording = true;
    socket.emit("start_recording");
    startBtn.disabled = true;
    stopBtn.disabled = false;
    audioChunks = [];
    if (transcriptDisplay) {
      transcriptDisplay.textContent = "";
    }
    sentimentHistory = [];
    intentHistory = [];
    emotionHistory = [];
  } catch (error) {
    console.error("Error starting recording:", error);
    alert("Error accessing microphone: " + error.message);
  }
}

// Stop recording
function stopRecording() {
  if (!isRecording) {
    return;
  }

  isRecording = false;
  if (stopBtn) stopBtn.disabled = true;

  if (audioContext) {
    try {
      audioContext.close();
    } catch (e) {
      console.log("AudioContext already closed");
    }
    audioContext = null;
  }

  if (stream) {
    stream.getTracks().forEach((track) => {
      try {
        track.stop();
      } catch (e) {
        console.log("Track already stopped");
      }
    });
    stream = null;
  }

  socket.emit("stop_recording");
  updateStatus("processing", "Processing...");

  // Re-enable start button after a delay
  setTimeout(() => {
    if (startBtn) startBtn.disabled = false;
    updateStatus("ready", "Ready");
  }, 2000);
}

// Handle file upload
async function handleFileUpload(event) {
  const file = event.target.files[0];
  if (!file) return;

  const reader = new FileReader();
  reader.onload = async (e) => {
    const arrayBuffer = e.target.result;

    // Convert audio file to WAV format if needed
    try {
      const audioContext = new (window.AudioContext ||
        window.webkitAudioContext)();
      const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);

      // Convert to 16kHz mono
      const offlineContext = new OfflineAudioContext(
        1,
        audioBuffer.duration * 16000,
        16000
      );
      const source = offlineContext.createBufferSource();
      source.buffer = audioBuffer;
      source.connect(offlineContext.destination);
      source.start();

      const resampledBuffer = await offlineContext.startRendering();
      const int16Data = new Int16Array(resampledBuffer.length);

      for (let i = 0; i < resampledBuffer.length; i++) {
        int16Data[i] = Math.max(
          -32768,
          Math.min(32767, resampledBuffer.getChannelData(0)[i] * 32768)
        );
      }

      const buffer = new ArrayBuffer(int16Data.length * 2);
      const view = new DataView(buffer);
      for (let i = 0; i < int16Data.length; i++) {
        view.setInt16(i * 2, int16Data[i], true); // little-endian
      }
      const base64Audio = btoa(
        String.fromCharCode.apply(null, new Uint8Array(buffer))
      );
      socket.emit("upload_audio", { audio: base64Audio });

      updateStatus("ready", "Processing audio...");
    } catch (error) {
      console.error("Error processing audio file:", error);
      alert("Error processing audio file: " + error.message);
    }
  };
  reader.readAsArrayBuffer(file);
}

// Analyze text
async function analyzeText() {
  const text = textInput.value.trim();
  if (!text) {
    alert("Please enter some text to analyze");
    return;
  }

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text }),
    });

    const data = await response.json();

    if (response.ok) {
      updateSentiment(data.sentiment);
      updateIntent(data.intent);
      updateTranscript(text);

      textAnalysisResult.innerHTML = `
                <h3>Analysis Results:</h3>
                <p><strong>Sentiment:</strong> ${data.sentiment.sentiment} (${(
        data.sentiment.confidence * 100
      ).toFixed(1)}% confidence)</p>
                <p><strong>Intent:</strong> ${data.intent.intent} (${(
        data.intent.confidence * 100
      ).toFixed(1)}% confidence)</p>
                ${
                  data.intent.all_intents
                    ? `
                    <p><strong>Other possible intents:</strong></p>
                    <ul class="intent-list">
                        ${Object.entries(data.intent.all_intents)
                          .map(
                            ([intent, score]) =>
                              `<li>${intent}: ${(score * 100).toFixed(1)}%</li>`
                          )
                          .join("")}
                    </ul>
                `
                    : ""
                }
            `;
      textAnalysisResult.classList.add("show");
    } else {
      alert("Error: " + (data.error || "Unknown error"));
    }
  } catch (error) {
    console.error("Error analyzing text:", error);
    alert("Error analyzing text: " + error.message);
  }
}

// Update status
function updateStatus(status, text) {
  statusDot.className = `status-dot ${status}`;
  statusText.textContent = text;
}

// Update transcript
function updateTranscript(text, isPartial = false) {
  if (!transcriptDisplay) return;

  if (isPartial) {
    transcriptDisplay.textContent = text + " (listening...)";
  } else {
    transcriptDisplay.textContent = text || "";
    if (transcriptDisplay.scrollHeight > transcriptDisplay.clientHeight) {
      transcriptDisplay.scrollTop = transcriptDisplay.scrollHeight;
    }
  }
}

// Update sentiment display
function updateSentiment(sentimentData) {
  if (!sentimentLabel || !sentimentValue || !sentimentBar) return;

  const sentiment = sentimentData.sentiment || "NEUTRAL";
  const confidence = (sentimentData.confidence || 0) * 100;

  sentimentLabel.textContent = sentiment;
  sentimentLabel.className = `sentiment-label ${sentiment.toLowerCase()}`;

  sentimentValue.textContent = `${confidence.toFixed(1)}%`;
  sentimentBar.style.width = `${confidence}%`;
}

// Update intent display
function updateIntent(intentData) {
  if (!intentLabel || !intentValue || !intentBar) return;

  const intent = intentData.intent || "UNKNOWN";
  const confidence = (intentData.confidence || 0) * 100;

  intentLabel.textContent = intent.replace(/_/g, " ");
  intentValue.textContent = `${confidence.toFixed(1)}%`;
  intentBar.style.width = `${confidence}%`;
}

// Update emotion display
function updateEmotion(emotionData) {
  if (!emotionLabel || !emotionValue || !emotionBar) return;

  const emotion = emotionData.emotion || "NEUTRAL";
  const confidence = (emotionData.confidence || 0) * 100;

  emotionLabel.textContent = emotion.replace(/_/g, " ");
  emotionValue.textContent = `${confidence.toFixed(1)}%`;
  emotionBar.style.width = `${confidence}%`;

  const emotionCard = document.getElementById("emotionCard");
  if (emotionCard) {
    const emotionLower = emotion.toLowerCase();
    emotionCard.style.borderLeftColor =
      emotionLower.includes("happy") || emotionLower.includes("joy")
        ? "#059669"
        : emotionLower.includes("sad")
        ? "#2563eb"
        : emotionLower.includes("angry") || emotionLower.includes("fear")
        ? "#dc2626"
        : "#6c757d";
  }
}

// Update history
function updateHistory(sentimentData, intentData, emotionData = null) {
  const timestamp = Date.now();

  if (sentimentData && sentimentData.sentiment) {
    sentimentHistory.push({
      sentiment: sentimentData.sentiment,
      score: sentimentData.confidence || sentimentData.score || 0,
      timestamp: timestamp,
    });
  }

  if (intentData && intentData.intent) {
    intentHistory.push({
      intent: intentData.intent,
      score: intentData.confidence || intentData.score || 0,
      timestamp: timestamp,
    });
  }

  if (emotionData && emotionData.emotion) {
    emotionHistory.push({
      emotion: emotionData.emotion,
      score: emotionData.confidence || emotionData.score || 0,
      timestamp: timestamp,
    });
  }

  // Keep only last 50 entries
  if (sentimentHistory.length > 50) {
    sentimentHistory.shift();
  }
  if (intentHistory.length > 50) {
    intentHistory.shift();
  }
  if (emotionHistory.length > 50) {
    emotionHistory.shift();
  }

  // Update charts immediately
  updateSentimentChart();
  updateIntentChart();
  if (emotionData) {
    updateEmotionChart();
    updateEmotionHeatmap(emotionData);
  }
}
// Display recordings in UI
function displayRecordings(recordings) {
  const recordingsList = document.getElementById("recordingsList");
  if (!recordingsList) return;

  if (recordings.length === 0) {
    recordingsList.innerHTML =
      '<div class="no-recordings">No recordings yet. Start recording to see your transcripts here!</div>';
    return;
  }

  // Clear previous content
  recordingsList.innerHTML = "";

  // Create recording items and append to scrollable container
  recordings.forEach((recording) => {
    const recordingDiv = document.createElement("div");
    recordingDiv.className = "recording-item";

    // Parse database timestamp (matches CSV format: YYYY-MM-DD HH:MM:SS)
    // The timestamp is already in local system time format from database
    let dateStr;
    if (recording.created_at) {
      // Database/CSV format: "YYYY-MM-DD HH:MM:SS" (local time, no timezone)
      // Display it in a readable format matching the CSV
      const timestamp = recording.created_at;

      // If it's already in the expected format, format it nicely
      if (
        timestamp.includes(" ") &&
        timestamp.match(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)
      ) {
        // Format: "Nov 3, 2025, 21:43:11" to match CSV readability
        const [datePart, timePart] = timestamp.split(" ");
        const [year, month, day] = datePart.split("-").map(Number);
        const date = new Date(year, month - 1, day);

        const monthNames = [
          "Jan",
          "Feb",
          "Mar",
          "Apr",
          "May",
          "Jun",
          "Jul",
          "Aug",
          "Sep",
          "Oct",
          "Nov",
          "Dec",
        ];
        const monthName = monthNames[month - 1];

        // Format time part (HH:MM:SS)
        dateStr = `${monthName} ${day}, ${year}, ${timePart}`;
      } else if (timestamp.includes("T") || timestamp.includes("Z")) {
        // ISO format - convert to local
        const date = new Date(timestamp);
        const year = date.getFullYear();
        const month = date.getMonth() + 1;
        const day = date.getDate();
        const hours = String(date.getHours()).padStart(2, "0");
        const minutes = String(date.getMinutes()).padStart(2, "0");
        const seconds = String(date.getSeconds()).padStart(2, "0");
        const monthNames = [
          "Jan",
          "Feb",
          "Mar",
          "Apr",
          "May",
          "Jun",
          "Jul",
          "Aug",
          "Sep",
          "Oct",
          "Nov",
          "Dec",
        ];
        dateStr = `${
          monthNames[month - 1]
        } ${day}, ${year}, ${hours}:${minutes}:${seconds}`;
      } else {
        // Fallback: use as-is
        dateStr = timestamp;
      }
    } else {
      // No timestamp available
      dateStr = "Unknown";
    }

    const sentimentClass = recording.sentiment
      ? recording.sentiment.toLowerCase()
      : "neutral";
    const sentimentScore = recording.sentiment_score
      ? (recording.sentiment_score * 100).toFixed(1) + "%"
      : "N/A";
    const intentScore = recording.intent_score
      ? (recording.intent_score * 100).toFixed(1) + "%"
      : "N/A";
    const emotionScore = recording.emotion_score
      ? (recording.emotion_score * 100).toFixed(1) + "%"
      : "N/A";

    recordingDiv.innerHTML = `
      <div class="recording-header">
        <div>
          <span class="recording-id">Recording #${recording.id}</span>
          <span class="recording-date">${dateStr}</span>
        </div>
      </div>
      <div class="recording-transcript">
        ${
          recording.full_transcript ||
          recording.transcript ||
          "No transcript available"
        }
      </div>
      <div class="recording-analysis">
        ${
          recording.sentiment
            ? `
          <span class="recording-badge sentiment-badge ${sentimentClass}">
            Sentiment: ${recording.sentiment} (${sentimentScore})
          </span>
        `
            : ""
        }
        ${
          recording.intent
            ? `
          <span class="recording-badge intent-badge">
            Intent: ${recording.intent.replace(/_/g, " ")} (${intentScore})
          </span>
        `
            : ""
        }
        ${
          recording.emotion
            ? `
          <span class="recording-badge emotion-badge">
            Emotion: ${recording.emotion.replace(/_/g, " ")} (${emotionScore})
          </span>
        `
            : ""
        }
      </div>
    `;

    recordingsList.appendChild(recordingDiv);
  });
}

// Fetch recordings on page load
async function fetchRecordings() {
  try {
    const response = await fetch("/api/recordings");
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    const data = await response.json();
    if (data.recordings && Array.isArray(data.recordings)) {
      // Sort by ID descending to show newest first
      const sortedRecordings = [...data.recordings].sort(
        (a, b) => (b.id || 0) - (a.id || 0)
      );
      displayRecordings(sortedRecordings);
      console.log(
        `✅ Loaded ${sortedRecordings.length} recordings from database`
      );
    } else {
      console.warn("⚠️ No recordings found or invalid data format");
      displayRecordings([]);
    }
  } catch (error) {
    console.error("❌ Error fetching recordings:", error);
    // Show empty state on error
    displayRecordings([]);
  }
}

// Initialize charts
function initializeCharts() {
  // Sentiment Over Time Chart
  const sentimentCtx = document.getElementById("sentimentChart");
  if (sentimentCtx) {
    sentimentChart = new Chart(sentimentCtx, {
      type: "line",
      data: {
        labels: [],
        datasets: [
          {
            label: "Positive",
            data: [],
            borderColor: "#059669",
            backgroundColor: "rgba(5, 150, 105, 0.1)",
            tension: 0.4,
          },
          {
            label: "Negative",
            data: [],
            borderColor: "#dc2626",
            backgroundColor: "rgba(220, 38, 38, 0.1)",
            tension: 0.4,
          },
          {
            label: "Neutral",
            data: [],
            borderColor: "#6c757d",
            backgroundColor: "rgba(108, 117, 125, 0.1)",
            tension: 0.4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: true, position: "top" },
        },
        scales: {
          y: { beginAtZero: true, max: 100 },
        },
      },
    });
  }

  // Intent Confidence Chart
  const intentCtx = document.getElementById("intentChart");
  if (intentCtx) {
    intentChart = new Chart(intentCtx, {
      type: "bar",
      data: {
        labels: [],
        datasets: [
          {
            label: "Confidence",
            data: [],
            backgroundColor: "#4f46e5",
            borderColor: "#4338ca",
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          y: { beginAtZero: true, max: 100 },
        },
      },
    });
  }

  // Emotion Over Time Chart
  const emotionCtx = document.getElementById("emotionChart");
  if (emotionCtx) {
    emotionChart = new Chart(emotionCtx, {
      type: "line",
      data: {
        labels: [],
        datasets: [
          {
            label: "HAPPY",
            data: [],
            borderColor: "#059669",
            backgroundColor: "rgba(5, 150, 105, 0.1)",
            tension: 0.4,
          },
          {
            label: "SAD",
            data: [],
            borderColor: "#2563eb",
            backgroundColor: "rgba(37, 99, 235, 0.1)",
            tension: 0.4,
          },
          {
            label: "ANGRY",
            data: [],
            borderColor: "#dc2626",
            backgroundColor: "rgba(220, 38, 38, 0.1)",
            tension: 0.4,
          },
          {
            label: "NEUTRAL",
            data: [],
            borderColor: "#6c757d",
            backgroundColor: "rgba(108, 117, 125, 0.1)",
            tension: 0.4,
          },
          {
            label: "FEAR",
            data: [],
            borderColor: "#7c3aed",
            backgroundColor: "rgba(124, 58, 237, 0.1)",
            tension: 0.4,
          },
          {
            label: "SURPRISE",
            data: [],
            borderColor: "#f59e0b",
            backgroundColor: "rgba(245, 158, 11, 0.1)",
            tension: 0.4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: true, position: "top" },
        },
        scales: {
          y: { beginAtZero: true, max: 100 },
        },
      },
    });
  }

  // Emotion Intensity Heatmap
  const heatmapCtx = document.getElementById("emotionHeatmap");
  if (heatmapCtx) {
    emotionHeatmap = new Chart(heatmapCtx, {
      type: "bubble",
      data: {
        datasets: [],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: true, position: "top" },
        },
        scales: {
          x: {
            title: { display: true, text: "Time (seconds)" },
            beginAtZero: true,
          },
          y: {
            title: { display: true, text: "Emotion" },
            type: "category",
            labels: ["HAPPY", "SAD", "ANGRY", "NEUTRAL", "FEAR", "SURPRISE"],
          },
        },
      },
    });
  }
}

// Update Sentiment Chart
function updateSentimentChart() {
  if (!sentimentChart) return;

  if (sentimentHistory.length === 0) {
    // Clear chart if no data
    sentimentChart.data.labels = [];
    sentimentChart.data.datasets[0].data = [];
    sentimentChart.data.datasets[1].data = [];
    sentimentChart.data.datasets[2].data = [];
    sentimentChart.update("none");
    return;
  }

  // Use index-based labels for time series
  const labels = sentimentHistory.map((_, i) => {
    const entryNum = i + 1;
    return entryNum <= 10
      ? `#${entryNum}`
      : entryNum % 5 === 0
      ? `#${entryNum}`
      : "";
  });

  // Extract confidence scores for each sentiment type
  const positive = sentimentHistory.map((h) => {
    const sentimentUpper = (h.sentiment || "").toUpperCase();
    return sentimentUpper === "POSITIVE"
      ? (h.score || h.confidence || 0) * 100
      : 0;
  });
  const negative = sentimentHistory.map((h) => {
    const sentimentUpper = (h.sentiment || "").toUpperCase();
    return sentimentUpper === "NEGATIVE"
      ? (h.score || h.confidence || 0) * 100
      : 0;
  });
  const neutral = sentimentHistory.map((h) => {
    const sentimentUpper = (h.sentiment || "").toUpperCase();
    return sentimentUpper === "NEUTRAL"
      ? (h.score || h.confidence || 0) * 100
      : 0;
  });

  sentimentChart.data.labels = labels;
  sentimentChart.data.datasets[0].data = positive;
  sentimentChart.data.datasets[1].data = negative;
  sentimentChart.data.datasets[2].data = neutral;
  sentimentChart.update();
}

// Update Intent Chart
function updateIntentChart() {
  if (!intentChart || intentHistory.length === 0) return;

  const intents = {};
  intentHistory.forEach((h) => {
    if (!intents[h.intent]) {
      intents[h.intent] = [];
    }
    intents[h.intent].push(h.score * 100);
  });

  const labels = Object.keys(intents);
  const data = labels.map((intent) => {
    const scores = intents[intent];
    return scores.reduce((a, b) => a + b, 0) / scores.length;
  });

  intentChart.data.labels = labels.map((l) => l.replace(/_/g, " "));
  intentChart.data.datasets[0].data = data;
  intentChart.update("none");
}

// Update Emotion Chart
function updateEmotionChart() {
  if (!emotionChart) return;

  if (emotionHistory.length === 0) {
    // Clear chart if no data
    emotionChart.data.labels = [];
    emotionChart.data.datasets.forEach((d) => (d.data = []));
    emotionChart.update("none");
    return;
  }

  // Use index-based labels for time series
  const labels = emotionHistory.map((_, i) => {
    const entryNum = i + 1;
    return entryNum <= 10
      ? `#${entryNum}`
      : entryNum % 5 === 0
      ? `#${entryNum}`
      : "";
  });

  const emotions = ["HAPPY", "SAD", "ANGRY", "NEUTRAL", "FEAR", "SURPRISE"];

  emotions.forEach((emotion, idx) => {
    const data = emotionHistory.map((h) => {
      const emotionUpper = (h.emotion || "").toUpperCase();
      return emotionUpper === emotion
        ? (h.score || h.confidence || 0) * 100
        : 0;
    });
    if (emotionChart.data.datasets[idx]) {
      emotionChart.data.datasets[idx].data = data;
    }
  });

  emotionChart.data.labels = labels;
  emotionChart.update();
}

// Update Emotion Heatmap
function updateEmotionHeatmap(emotionData) {
  if (!emotionHeatmap || !emotionData) return;

  const emotionMap = {
    HAPPY: 0,
    SAD: 1,
    ANGRY: 2,
    NEUTRAL: 3,
    FEAR: 4,
    SURPRISE: 5,
  };

  // Ensure emotion is uppercase
  const emotion = (emotionData.emotion || "NEUTRAL").toUpperCase();
  const yIndex = emotionMap[emotion] !== undefined ? emotionMap[emotion] : 3;
  const timeSinceStart =
    emotionData.time_since_start || emotionData.timestamp || 0;
  const confidence =
    (emotionData.confidence || emotionData.emotion_confidence || 0) * 100;

  // Find or create dataset for this emotion
  let datasetIndex = emotionHeatmap.data.datasets.findIndex(
    (ds) => ds.label === emotion
  );

  if (datasetIndex === -1) {
    const colors = {
      HAPPY: "rgba(5, 150, 105, 0.6)",
      SAD: "rgba(37, 99, 235, 0.6)",
      ANGRY: "rgba(220, 38, 38, 0.6)",
      NEUTRAL: "rgba(108, 117, 125, 0.6)",
      FEAR: "rgba(124, 58, 237, 0.6)",
      SURPRISE: "rgba(245, 158, 11, 0.6)",
    };

    emotionHeatmap.data.datasets.push({
      label: emotion,
      data: [],
      backgroundColor: colors[emotion] || "rgba(108, 117, 125, 0.6)",
      borderColor: colors[emotion] || "rgba(108, 117, 125, 0.8)",
    });
    datasetIndex = emotionHeatmap.data.datasets.length - 1;
  }

  // Add new data point (x: time, y: emotion index, r: confidence)
  emotionHeatmap.data.datasets[datasetIndex].data.push({
    x: timeSinceStart,
    y: yIndex,
    r: Math.max(5, confidence / 2), // Bubble size based on confidence
  });

  emotionHeatmap.update("none");
}

// Initialize - Load recordings on page load
document.addEventListener("DOMContentLoaded", function () {
  // Initialize charts first
  initializeCharts();

  // Fetch recordings from database when page loads
  fetchRecordings();
});

// Initialize status
updateStatus("ready", "Ready");
console.log("App initialized - Loading recordings from database...");
