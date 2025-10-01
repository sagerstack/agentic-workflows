# Google Gemini CLI - Official Documentation

## Overview

Gemini CLI is an open-source AI agent that brings the power of Gemini directly into your terminal. It provides lightweight access to Gemini, giving you the most direct path from your prompt to Google's model. The CLI uses a "reason and act (ReAct) loop" to complete complex tasks like bug fixing, feature creation, and test coverage improvement.

**Current Status:** Preview (Pre-GA Offerings Terms apply)

## Installation Methods

### 1. Instant Run (No Installation Required)
```bash
npx https://github.com/google-gemini/gemini-cli
```

### 2. Global NPM Install
```bash
npm install -g @google/gemini-cli
```

### 3. Homebrew (macOS/Linux)
```bash
brew install gemini-cli
```

### 4. Google Cloud Shell
- Available without additional setup in Google Cloud Shell
- Access via `gemini` command

## System Requirements

- **Node.js:** Version 20 or higher
- **Platforms:** macOS, Linux, Windows
- **Cloud Shell:** Pre-installed and ready to use

## Authentication Methods

### 1. Login with Google Account (Recommended)

**Benefits:**
- Free tier: 60 requests/min, 1,000 requests/day
- No API key management required
- Access to Gemini 2.5 Pro with 1 million token context window

**Setup:**
```bash
gemini
# Select "Login with Google" when prompted
```

**Special Considerations:**
- Google Workspace accounts may require additional configuration
- Developer Program participants may have different access
- Users under 18 have restrictions
- Some regions may not be supported

### 2. Gemini API Key

**Benefits:**
- Free tier: 100 requests/day
- Direct API access
- Suitable for automation

**Setup:**
1. Get API key from: https://aistudio.google.com/app/apikey
2. Set environment variable:
```bash
export GEMINI_API_KEY="YOUR_API_KEY"
gemini
```

### 3. Vertex AI Authentication

**For Enterprise Use:**
- Advanced security and compliance
- Higher rate limits
- Two sub-options available

#### Option A: Vertex AI with API Key
```bash
export GOOGLE_API_KEY="YOUR_API_KEY"
export GOOGLE_GENAI_USE_VERTEXAI=true
gemini
```

#### Option B: Application Default Credentials (ADC)
```bash
# Using gcloud
gcloud auth application-default login

# Or using Service Account JSON key
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service-account-key.json"
```

### 4. Cloud Shell Authentication
- Automatic authentication in Google Cloud Shell
- Uses logged-in user credentials
- Default method when no other configuration is present

## Environment Configuration

### Environment Variables

**Primary Variables:**
- `GEMINI_API_KEY` - For Gemini API authentication
- `GOOGLE_API_KEY` - For Vertex AI authentication
- `GOOGLE_GENAI_USE_VERTEXAI` - Enable Vertex AI mode
- `GOOGLE_APPLICATION_CREDENTIALS` - Service account key path

### Environment Files

**Recommended Location:** `.gemini/.env`
**Alternative Location:** `.env`

**Search Order:**
1. Current directory: `.gemini/.env`
2. Current directory: `.env`
3. Home directory: `~/.gemini/.env`
4. Home directory: `~/.env`

**Example `.gemini/.env` file:**
```
GEMINI_API_KEY=your_api_key_here
# or
GOOGLE_API_KEY=your_vertex_ai_key
GOOGLE_GENAI_USE_VERTEXAI=true
```

## Basic Usage

### Interactive Mode
```bash
# Start in current directory
gemini

# Include additional directories
gemini --include-directories ../lib,../docs

# Use specific model
gemini -m gemini-2.5-flash
```

### Non-Interactive/Scripting Mode
```bash
# Single prompt execution
gemini -p "Explain the architecture of this codebase"

# Headless environment (requires environment variables)
GEMINI_API_KEY="your_key" gemini -p "Analyze this code"
```

## Practical Examples

### 1. Start New Project
```bash
cd new-project/
gemini
> Write me a Discord bot that answers questions using a FAQ.md file
```

### 2. Analyze Existing Code
```bash
git clone https://github.com/google-gemini/gemini-cli
cd gemini-cli
gemini
> Give me a summary of all of the changes that went in yesterday
```

### 3. Code Review and Improvement
```bash
gemini
> Review this code for potential bugs and suggest improvements
```

## Key Features

- **Code Understanding:** Deep analysis of codebases
- **Code Generation:** Create new features and components
- **Bug Fixing:** Identify and fix issues
- **Test Coverage:** Improve test coverage
- **Documentation:** Generate and improve documentation
- **Built-in Tools:**
  - grep for searching
  - Terminal command execution
  - File read/write operations
  - Web search capabilities
  - Web fetch for external resources

## Integration

### VS Code Integration
- Integrated through Gemini Code Assist agent mode
- Shared quotas between CLI and VS Code extension
- Seamless workflow between terminal and editor

### Cloud Shell Integration
- Pre-installed in Google Cloud Shell
- Automatic authentication
- No setup required

## Quotas and Limits

### Free Tier (Google Login)
- **Requests per minute:** 60
- **Requests per day:** 1,000
- **Model access:** Gemini 2.5 Pro
- **Context window:** 1 million tokens

### API Key Tier
- **Requests per day:** 100
- **Model access:** Varies by key type

### Enterprise (Vertex AI)
- Higher limits based on plan
- Enhanced security and compliance
- Custom quotas available

## Troubleshooting

### Common Issues

#### 1. Authentication Failures
**Symptoms:** 404 "Requested entity was not found"
**Solutions:**
- Verify API key is correct and active
- Check if Gemini API is enabled in your project
- Ensure billing is set up (required for API access)
- Try re-authenticating: `gemini auth logout && gemini auth login`

#### 2. Environment Configuration
**Symptoms:** CLI not finding credentials
**Solutions:**
- Check environment variable names (case-sensitive)
- Verify `.env` file location and format
- Use absolute paths for service account keys

#### 3. Network/Proxy Issues
**Symptoms:** Connection timeouts or failures
**Solutions:**
- Check firewall settings
- Configure proxy if required
- Verify internet connectivity

#### 4. Headless/Non-Interactive Environments
**Requirements:**
- Must use environment variables
- Cannot use browser-based authentication
- Use API key or ADC methods only

### Security Best Practices

1. **API Key Management:**
   - Never commit API keys to version control
   - Use environment files (add to `.gitignore`)
   - Rotate keys regularly
   - Use least-privilege access

2. **Environment Files:**
   - Place in `.gemini/.env` to isolate from other tools
   - Set appropriate file permissions (600)
   - Don't share environment files

3. **Enterprise Environments:**
   - Use Service Account keys
   - Implement proper key rotation
   - Monitor API usage and costs

## Advanced Configuration

### Custom Models
```bash
# List available models
gemini models list

# Use specific model
gemini -m gemini-2.5-flash
gemini -m gemini-2.5-pro
```

### Project Structure
```bash
# Include specific directories
gemini --include-directories src,tests,docs

# Exclude patterns
gemini --exclude-patterns "*.log,*.tmp,node_modules"
```

### Output Formatting
```bash
# JSON output for scripting
gemini -p "Analyze code" --output-format json

# Markdown output
gemini -p "Generate docs" --output-format markdown
```

## Support and Resources

- **GitHub Repository:** https://github.com/google-gemini/gemini-cli
- **Official Documentation:** https://google-gemini.github.io/gemini-cli/
- **Google Cloud Docs:** https://cloud.google.com/gemini/docs/codeassist/gemini-cli
- **API Studio:** https://aistudio.google.com/
- **Issue Tracking:** GitHub Issues on official repository

## Known Limitations

- Currently in Preview status
- Limited support compared to GA products
- Some authentication methods have regional restrictions
- Quotas may change during preview period
- Feature set subject to change

---

*Last updated: September 2025*
*Source: Official Google Gemini CLI documentation*