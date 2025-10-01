# User Story US-010: Prettify JSON Log Formatting for Better Readability

**As a** developer debugging workflows and analyzing logs
**I want** JSON log entries to be formatted with proper indentation and multi-line structure
**So that** I can easily read and understand log content without manual formatting

## Story Details:
- **Epic**: Developer Experience Improvements
- **Priority**: Medium
- **Effort Estimate**: 2-3 story points
- **Sprint Goal**: Improve debugging and log analysis experience

## Current Problem:
- JSON logs are output as single-line, compact JSON strings
- Log entries are difficult to read and parse visually
- Debugging requires manual JSON formatting or external tools
- Complex log structures are hard to analyze in their current format
- Developer productivity is reduced when analyzing workflow execution logs

## Current Behavior:
```json
{"timestamp":"2024-01-15 10:30:45","level":"INFO","name":"workflow_engine","message":"Step completed successfully","step_id":"analyze_data","execution_time":2.5,"context":{"iteration":1,"workflow":"data_processing"}}
```

## Desired Behavior:
```json
{
  "timestamp": "2024-01-15 10:30:45",
  "level": "INFO",
  "name": "workflow_engine",
  "message": "Step completed successfully",
  "step_id": "analyze_data",
  "execution_time": 2.5,
  "context": {
    "iteration": 1,
    "workflow": "data_processing"
  }
}
```

## Acceptance Criteria:
- [ ] JSON log entries are formatted with proper indentation (2 or 4 spaces)
- [ ] Each JSON property appears on its own line
- [ ] Nested objects and arrays are properly indented
- [ ] Log readability is significantly improved for human consumption
- [ ] Performance impact is minimal for log output
- [ ] Configuration option to toggle between compact and pretty formatting
- [ ] Existing log parsing tools and scripts continue to work

## Implementation Tasks:
1. **Modify JsonFormatter**: Update `JsonFormatter.format()` method to use `json.dumps()` with `indent` parameter
2. **Add Configuration Option**: Allow toggle between compact and pretty formatting via environment variable or settings
3. **Performance Testing**: Ensure pretty formatting doesn't significantly impact logging performance
4. **Backward Compatibility**: Verify existing log processing tools can handle both formats
5. **Documentation**: Update logging documentation with new formatting options

## Technical Approach:
- Modify `src/workflow_engine/logging.py:JsonFormatter.format()` method
- Use `json.dumps(log_record, indent=2)` for pretty formatting
- Add configuration parameter to control formatting style
- Consider environment variable like `JSON_LOG_PRETTY=true` for control
- Maintain option for compact formatting when needed (e.g., production log aggregation)

## Configuration Options:
- **Environment Variable**: `JSON_LOG_PRETTY=true/false`
- **Default**: Pretty formatting enabled for development, configurable for production
- **Settings Integration**: Add to existing `Settings` class configuration

## Performance Considerations:
- Pretty formatting adds minor overhead due to indentation processing
- Monitor log output performance with large log volumes
- Provide compact option for high-throughput production scenarios

## Definition of Done:
- [ ] JSON logs are formatted with proper indentation and multi-line structure
- [ ] Configuration option implemented to control formatting
- [ ] All existing tests pass
- [ ] Log readability is demonstrably improved
- [ ] Performance impact is measured and acceptable
- [ ] Documentation updated with new formatting options
- [ ] Code review completed