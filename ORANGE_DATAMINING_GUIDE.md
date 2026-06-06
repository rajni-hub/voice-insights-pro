# Using analysis_history_export.csv in Orange Data Mining

## Component/Widget Used: **File Widget** (CSV Import)

In Orange Data Mining, you use the **File** widget to import your `analysis_history_export.csv`. This widget reads CSV files and converts them into Orange's data table format.

---

## CSV Structure

Your `analysis_history_export.csv` contains:

- **recording_id** (categorical) - Recording session identifier
- **timestamp** (datetime) - When the analysis was performed
- **text_segment** (text) - The transcribed text segment
- **sentiment** (categorical) - POSITIVE/NEGATIVE/NEUTRAL
- **sentiment_score** (numeric) - Confidence score (0.0-1.0)
- **intent** (categorical) - QUESTION/REQUEST/COMPLAINT/etc.
- **intent_score** (numeric) - Confidence score (0.0-1.0)
- **emotion** (categorical) - HAPPY/SAD/ANGRY/etc.
- **emotion_score** (numeric) - Confidence score (0.0-1.0)

---

## Use Cases & Analysis Workflows

### 1. **Time Series Analysis** 📈

**Purpose**: Track how sentiment, intent, and emotion change over time

**Workflow**:

```
File → Select Columns → Time Series
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose timestamp, sentiment_score, intent_score, emotion_score
- **Time Series** - Visualize trends over time

**Use For**:

- Identifying sentiment trends throughout meetings
- Finding peak emotional moments
- Tracking intent patterns over time
- Detecting conversation flow changes

---

### 2. **Sentiment Analysis Dashboard** 📊

**Purpose**: Visualize sentiment distribution and patterns

**Workflow**:

```
File → Select Columns → Distributions → Bar Chart
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose sentiment, sentiment_score
- **Distributions** - See frequency distribution
- **Bar Chart** - Visualize sentiment counts
- **Box Plot** - Show sentiment_score distribution by sentiment type

**Use For**:

- Understanding overall sentiment breakdown (POSITIVE vs NEGATIVE vs NEUTRAL)
- Identifying which recordings have extreme sentiments
- Comparing sentiment scores across different recordings

---

### 3. **Intent Classification Analysis** 🎯

**Purpose**: Analyze what types of intents are most common

**Workflow**:

```
File → Select Columns → Distributions → Pie Chart
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose intent, intent_score
- **Distributions** - Frequency of each intent type
- **Pie Chart** - Visualize intent distribution
- **Scatter Plot** - Plot intent_score vs sentiment_score

**Use For**:

- Identifying most common conversation intents (QUESTIONS, REQUESTS, COMPLAINTS)
- Finding correlations between intent and sentiment
- Understanding communication patterns in business meetings

---

### 4. **Emotion Tracking** 😊😢😠

**Purpose**: Analyze emotional patterns in conversations

**Workflow**:

```
File → Select Columns → Box Plot → Heat Map
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose emotion, emotion_score, timestamp
- **Box Plot** - Show emotion score distributions
- **Heat Map** - Visualize emotion intensity over time
- **Mosaic Display** - Show emotion × sentiment cross-tabulation

**Use For**:

- Identifying emotional triggers in conversations
- Finding correlations between emotion and sentiment
- Detecting emotional peaks and valleys during meetings

---

### 5. **Correlation Analysis** 🔗

**Purpose**: Find relationships between sentiment, intent, and emotion scores

**Workflow**:

```
File → Select Columns → Correlation Matrix → Network Graph
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose sentiment_score, intent_score, emotion_score
- **Correlation Matrix** - Compute correlations
- **Scatter Plot Matrix** - Visualize pairwise relationships
- **Network Graph** - Show relationships between variables

**Use For**:

- Finding if high sentiment scores correlate with high emotion scores
- Understanding if certain intents lead to specific emotions
- Identifying patterns in business conversation dynamics

---

### 6. **Text Mining & Word Analysis** 📝

**Purpose**: Analyze text segments for keywords and patterns

**Workflow**:

```
File → Select Columns → Word Cloud → Text Analysis
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose text_segment
- **Word Cloud** - Visualize most common words
- **Bag of Words** - Convert text to features
- **Topic Modeling** - Find hidden topics in conversations

**Use For**:

- Identifying key business terms and phrases
- Finding frequently discussed topics
- Understanding conversation themes

---

### 7. **Recording-Level Analysis** 🎙️

**Purpose**: Analyze patterns by recording session

**Workflow**:

```
File → Select Columns → Group By → Aggregate → Visualizations
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose recording_id, sentiment_score, intent_score, emotion_score
- **Group By** - Group by recording_id
- **Aggregate** - Calculate mean/max/min scores per recording
- **Bar Chart** - Compare recordings

**Use For**:

- Identifying which recordings had the most positive/negative sentiment
- Finding recordings with specific intent patterns
- Comparing emotional intensity across different meetings

---

### 8. **Predictive Analysis** 🔮

**Purpose**: Predict sentiment/emotion based on text features

**Workflow**:

```
File → Select Columns → Feature Construction → Model → Predictions
```

**Widgets**:

- **File** - Import CSV
- **Select Columns** - Choose text_segment, sentiment, emotion
- **Bag of Words** - Convert text to features
- **Test & Score** - Train models (Naive Bayes, SVM, etc.)
- **Predictions** - Predict sentiment/emotion for new text

**Use For**:

- Building models to predict sentiment from text
- Classifying emotions based on text patterns
- Automated conversation analysis

---

## Recommended Orange Workflow

### Complete Analysis Dashboard:

```
File (analysis_history_export.csv)
    ├─→ Select Columns (sentiment, sentiment_score)
    │   └─→ Distributions → Bar Chart
    │
    ├─→ Select Columns (intent, intent_score)
    │   └─→ Distributions → Pie Chart
    │
    ├─→ Select Columns (emotion, emotion_score)
    │   └─→ Box Plot → Heat Map
    │
    ├─→ Select Columns (timestamp, sentiment_score, emotion_score)
    │   └─→ Time Series
    │
    └─→ Select Columns (sentiment_score, intent_score, emotion_score)
        └─→ Correlation Matrix → Scatter Plot Matrix
```

---

## Key Insights You Can Extract

1. **Sentiment Trends**: Track how sentiment changes over time during meetings
2. **Intent Patterns**: Identify most common communication intents in business conversations
3. **Emotion Dynamics**: Understand emotional flow and intensity in conversations
4. **Correlations**: Find relationships between sentiment, intent, and emotion
5. **Recording Comparison**: Compare different recording sessions for patterns
6. **Text Patterns**: Identify keywords and phrases that correlate with specific sentiments/emotions

---

## Orange Widgets Specifically Useful

1. **File Widget** - Import CSV file
2. **Select Columns** - Choose relevant columns
3. **Distributions** - Frequency analysis
4. **Box Plot** - Score distributions
5. **Scatter Plot** - Relationship visualization
6. **Time Series** - Temporal analysis
7. **Heat Map** - Emotion intensity visualization
8. **Correlation Matrix** - Find relationships
9. **Mosaic Display** - Cross-tabulation analysis
10. **Word Cloud** - Text visualization

---

## Tips for Orange Data Mining

1. **Data Type Detection**: Orange automatically detects data types, but you may need to:

   - Set `timestamp` as **DateTime**
   - Set `sentiment`, `intent`, `emotion` as **Categorical**
   - Set `*_score` columns as **Numeric**

2. **Missing Values**: Handle empty cells (Orange will mark them as missing)

3. **Text Analysis**: Orange has limited text mining capabilities. For advanced text analysis, consider exporting to Python with pandas/NLTK or use Orange's Text add-on.

4. **Large Datasets**: If you have many recordings, use **Sample** widget to work with subsets for faster analysis.

5. **Export Results**: Use **Save Data** widget to export processed/filtered data back to CSV.

---

## Example: Quick Sentiment Analysis Workflow

```
1. File Widget → Load analysis_history_export.csv
2. Select Columns → Choose: sentiment, sentiment_score
3. Distributions Widget → See frequency breakdown
4. Bar Chart Widget → Visualize sentiment counts
5. Box Plot Widget → Show sentiment_score distribution by sentiment type
```

**Result**: You'll see:

- How many POSITIVE, NEGATIVE, NEUTRAL entries
- Average confidence scores for each sentiment type
- Distribution patterns

---

## Why Use Orange for This Data?

✅ **Visual Analysis**: Easy drag-and-drop workflow creation
✅ **No Coding Required**: GUI-based analysis
✅ **Multiple Visualizations**: Built-in charts and graphs
✅ **Statistical Tools**: Built-in correlation, distribution analysis
✅ **Data Preprocessing**: Built-in data cleaning and transformation
✅ **Interactive Exploration**: Explore data visually before modeling

---

## Export from Orange

After analysis, you can:

- Export filtered data using **Save Data** widget
- Export visualizations as images
- Export statistics to CSV/Excel
- Create reports using **Report** widget

---

This CSV file is perfect for **time-series analysis**, **sentiment tracking**, **emotion pattern detection**, and **intent classification** in business meeting contexts! 🎯📊
