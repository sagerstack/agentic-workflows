# Purpose
This document will track all the code review points suggested by the human. Must be fixed and marked as completed

# Review Points

## Important
- [x] Change input parameters of workflow yaml from name, value to key:value, for e.g. arg1:problem arg2:idea, etc.
- [x] Conversational text should be the resolved text, parameter inputs should be resolved to actual text
- [ ] Bash command timeout should be configurable for both .env and .env.test files- set to 5 mins as default
- [ ] Add support for output: file. Generate a new workflow that builds on the multi-agent chat workflow, but writes the conversation to a file
- [ ] .env file should be used for all configurations. Create a new attribute in both .env and .env.test for logs file location called WF_LOG_PATH and WF_CONVERSATION_PATH. Logs generated from the main script should be stored under ./out/workflow/logs. Conversations under ./out/workflow/conversations. Logs generated from tests should be stored under tests/out/logs. Conversations should be stored under tests/out/conversations.
- [ ] Logging enhancements
    - [ ] Include http response codes from the CLI/SDK used for Gemini, Claude and Cursor integration wherever applicable.  
    - [ ] Implement Seq for structured logs viewing and analysis. All logs from logs/ folder should be displayed. 
- [ ] Add support for parallel run instead of loop

## Good to Have
- [ ] timeout should be implemented in the workflow code, not passed to the individual CLI scripts as parameters
- [ ] conversational text doc should be generated per step and incrementally appended, not generated at the end of the workflow completion
- [ ] Detect claude errors from text since there is no error response code, potentially Multi-Signal Detection:
```
def _detect_error_response(self, response_text: str, prompt: str, metadata: dict) -> dict:
      signals = {
          "pattern_match": self._check_error_patterns(response_text),
          "length_anomaly": len(response_text) < 50 and "fact" in prompt.lower(),
          "execution_time": metadata.get("execution_time", 0) < 1.0,  # Too fast for real content
          "common_words": self._lacks_common_content_words(response_text),
          "error_keywords": self._contains_error_keywords(response_text)
      }

      # Weight the signals
      error_score = (
          signals["pattern_match"] * 0.4 +
          signals["length_anomaly"] * 0.2 +
          signals["error_keywords"] * 0.3 +
          signals["common_words"] * 0.1
      )

      return {
          "is_error": error_score > 0.5,
          "confidence": error_score,
          "signals": signals,
          "detected_patterns": self._get_matched_patterns(response_text)
      }
```

