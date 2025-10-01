# User Story US-009: Disable Log File Generation and Relocate Conversation Files During Tests

**As a** developer running tests
**I want** to prevent log files from being created and move conversation files to a dedicated test location during test execution
**So that** my filesystem doesn't get cluttered with production log files while keeping test conversation files organized

## Story Details:
- **Epic**: Test Infrastructure Improvements
- **Priority**: Medium
- **Effort Estimate**: 3-4 story points
- **Sprint Goal**: Clean up test execution environment

## Current Problem:
- Tests are generating multiple log files in the `logs/` directory
- Conversation markdown files from tests mix with production files in `logs/conv/`
- Filesystem becomes cluttered with test-generated log files
- Test conversation files are not clearly separated from production files
- Unnecessary I/O overhead during test execution

## Acceptance Criteria:
- [ ] No log files are generated in the `logs/` directory during test runs
- [ ] Conversation files from tests are generated in `conv/tests/` directory instead of `logs/conv/`
- [ ] Console logging can still occur for debugging if needed
- [ ] Logging-specific tests (like `test_logging.py`) still work correctly
- [ ] Tests run without log file I/O overhead
- [ ] Test conversation files are clearly separated from production conversation files
- [ ] Existing log file and conversation functionality remains intact for non-test execution

## Implementation Tasks:
1. **Environment Detection**: Add test environment detection in logging and conversation configuration
2. **Modify Logging Setup**: Update `configure_logging()` to skip file handlers during tests
3. **Relocate Test Conversations**: Change conversation file path to `conv/tests/` during test runs
4. **Pytest Configuration**: Configure pytest to set test environment indicators
5. **Preserve Test Coverage**: Ensure logging tests can still create temporary files when needed
6. **Validation**: Verify no files created in `logs/` and conversations go to `conv/tests/` during test runs

## Technical Approach:
- Modify `src/workflow_engine/logging.py:configure_logging()` function
- Identify and modify conversation file generation logic to use `conv/tests/` path during tests
- Use environment variable or pytest detection to identify test context
- Skip file handler creation during tests but allow conversation files in test-specific location
- Maintain temporary file creation for tests that specifically test file functionality

## Definition of Done:
- [ ] Test suite runs without creating persistent log files
- [ ] Test conversation files are created in `conv/tests/` directory
- [ ] All existing tests pass
- [ ] Logging and conversation functionality works normally in production
- [ ] Code review completed
- [ ] Documentation updated if needed