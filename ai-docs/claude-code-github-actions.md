# Claude Code GitHub Actions Documentation

**Source:** [Official Claude Documentation](https://docs.claude.com/en/docs/claude-code/github-actions)
**Sample Implementations:** [Claude Code Action Examples](https://github.com/anthropics/claude-code-action/tree/main/examples)
**Extracted on:** 2025-09-22

## Overview

Claude Code GitHub Actions is an AI-powered automation tool that enables developers to integrate Claude directly into their GitHub workflows. This tool provides:

- **Instant PR creation**: Automatically create pull requests with AI-generated code
- **Automated code implementation**: Implement features with AI assistance
- **Bug fixing**: Automated bug detection and resolution
- **Project standards compliance**: Follow project-specific coding standards and guidelines
- **Secure GitHub integration**: Run securely within GitHub Actions runners

## Key Features

### AI-Powered Development
- Automatic code generation and implementation
- Intelligent bug detection and fixing
- Feature implementation based on issue descriptions
- Code review and improvement suggestions

### Project Integration
- Respects project-specific guidelines defined in `CLAUDE.md`
- Follows existing coding patterns and conventions
- Integrates with existing CI/CD workflows
- Maintains code quality standards

### Security & Control
- Secure execution within GitHub Actions runners
- Configurable permissions and access controls
- API key management through GitHub Secrets
- Review process for AI-generated code

## Setup Methods

### Quick Setup (Recommended)

1. **Open Claude Terminal**
   - Navigate to your project in Claude Code
   - Open the integrated terminal

2. **Run Installation Command**
   ```bash
   /install-github-app
   ```

3. **Follow Interactive Setup**
   - The command provides guided installation
   - Automatically configures necessary settings
   - Requires repository admin permissions

### Manual Setup

#### Step 1: Install Claude GitHub App
1. Navigate to your GitHub repository
2. Install the Claude GitHub App to your repository
3. Grant necessary permissions for code access and PR creation

#### Step 2: Configure Repository Secrets
1. Go to repository Settings > Secrets and variables > Actions
2. Add `ANTHROPIC_API_KEY` secret with your Claude API key
3. Optionally configure cloud provider credentials (see Authentication Options)

#### Step 3: Add Workflow File
1. Create `.github/workflows/claude-code.yml` in your repository
2. Copy the appropriate workflow configuration (see Configuration Examples)
3. Commit and push the workflow file

## Authentication Options

### Direct Claude API (Simplest)
- **Required Secret**: `ANTHROPIC_API_KEY`
- **Setup**: Add your Claude API key to repository secrets
- **Use Case**: Direct integration with Claude's API

### AWS Bedrock Integration
- **Required Secrets**:
  - `AWS_ROLE_TO_ASSUME`
  - AWS OIDC configuration
- **Benefits**: Enterprise-grade AWS integration
- **Use Case**: Organizations using AWS infrastructure

### Google Vertex AI Integration
- **Required Secrets**:
  - `GCP_WORKLOAD_IDENTITY_PROVIDER`
  - `GCP_SERVICE_ACCOUNT`
- **Setup**: Requires Workload Identity Federation
- **Benefits**: Integrated with Google Cloud services
- **Use Case**: Organizations using Google Cloud Platform

## Configuration Examples

### Basic Workflow Configuration

```yaml
name: Claude Code
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
```

### Advanced Configuration with Custom Parameters

```yaml
name: Claude Code Advanced
on:
  issue_comment:
    types: [created]
  issues:
    types: [opened, edited]
jobs:
  claude:
    runs-on: ubuntu-latest
    permissions:
      contents: write
      pull-requests: write
      issues: read
    steps:
      - uses: anthropics/claude-code-action@v1
        with:
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          claude_args: |
            --model claude-3-5-sonnet-20241022
            --max-turns 10
            --timeout 300
```

### AWS Bedrock Configuration

```yaml
name: Claude Code with AWS Bedrock
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    permissions:
      id-token: write
      contents: write
      pull-requests: write
    steps:
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_TO_ASSUME }}
          aws-region: us-east-1
      - uses: anthropics/claude-code-action@v1
        with:
          provider: bedrock
          model: anthropic.claude-3-5-sonnet-20241022-v2:0
```

### Google Vertex AI Configuration

```yaml
name: Claude Code with Vertex AI
on:
  issue_comment:
    types: [created]
jobs:
  claude:
    runs-on: ubuntu-latest
    permissions:
      id-token: write
      contents: write
      pull-requests: write
    steps:
      - name: Authenticate to Google Cloud
        uses: google-github-actions/auth@v2
        with:
          workload_identity_provider: ${{ secrets.GCP_WORKLOAD_IDENTITY_PROVIDER }}
          service_account: ${{ secrets.GCP_SERVICE_ACCOUNT }}
      - uses: anthropics/claude-code-action@v1
        with:
          provider: vertex
          model: claude-3-5-sonnet@20241022
```

## CLAUDE.md Configuration

Create a `CLAUDE.md` file in your repository root to define project-specific guidelines:

```markdown
# Project Guidelines for Claude Code

## Coding Standards
- Use TypeScript for all new code
- Follow ESLint configuration
- Write unit tests for all functions
- Use meaningful variable names

## Review Criteria
- Code must pass all existing tests
- Documentation required for public APIs
- Follow established patterns in codebase
- Security best practices must be followed

## Project Structure
- Components in `/src/components/`
- Utilities in `/src/utils/`
- Tests in `/__tests__/` directories
- Documentation in `/docs/`
```

## Workflow Triggers

### Supported Triggers

1. **Issue Comments**
   ```yaml
   on:
     issue_comment:
       types: [created]
   ```

2. **Issue Creation/Editing**
   ```yaml
   on:
     issues:
       types: [opened, edited]
   ```

3. **Pull Request Comments**
   ```yaml
   on:
     pull_request:
       types: [opened]
     pull_request_review_comment:
       types: [created]
   ```

### Comment Commands

Use specific comment formats to trigger Claude actions:

- `@claude implement this feature`
- `@claude fix this bug`
- `@claude review this code`
- `@claude optimize performance`

## Advanced Configuration Options

### Custom Model Selection
```yaml
claude_args: |
  --model claude-3-5-sonnet-20241022
  --temperature 0.1
```

### Timeout Configuration
```yaml
claude_args: |
  --timeout 600
  --max-turns 15
```

### File Pattern Restrictions
```yaml
claude_args: |
  --include "src/**/*.ts"
  --exclude "node_modules/**"
```

## Best Practices

### Security
- **Never commit API keys directly** to your repository
- **Use GitHub Secrets** for all sensitive information
- **Limit action permissions** to minimum required scope
- **Review AI-generated code** before merging to main branch
- **Set up branch protection rules** to require reviews

### Performance
- **Configure appropriate timeouts** to prevent long-running jobs
- **Use specific triggers** rather than broad webhook events
- **Limit file patterns** to relevant code areas
- **Monitor API usage** to manage costs

### Code Quality
- **Define clear guidelines** in `CLAUDE.md`
- **Use consistent naming conventions**
- **Require tests** for new functionality
- **Set up automated checks** in your workflow

### Workflow Management
- **Test in development** before deploying to production
- **Use pull request workflows** for code review
- **Configure notifications** for workflow failures
- **Monitor workflow execution** regularly

## Troubleshooting

### Common Issues

#### GitHub App Not Installed
**Symptom**: Workflow doesn't trigger
**Solution**:
1. Verify Claude GitHub App is installed on repository
2. Check app permissions include necessary scopes
3. Ensure app is enabled for the repository

#### API Key Configuration Issues
**Symptom**: Authentication errors
**Solution**:
1. Verify `ANTHROPIC_API_KEY` is set in repository secrets
2. Check API key is valid and active
3. Ensure secret name matches workflow configuration

#### Workflow Permission Errors
**Symptom**: Workflow fails with permission denied
**Solution**:
```yaml
permissions:
  contents: write
  pull-requests: write
  issues: read
```

#### Comment Not Triggering Workflow
**Symptom**: Comments don't start Claude actions
**Solution**:
1. Check comment formatting includes `@claude`
2. Verify workflow trigger configuration
3. Ensure workflow file is in correct location

### Debugging Steps

1. **Check Workflow Logs**
   - Navigate to Actions tab in GitHub
   - Review execution logs for errors
   - Look for authentication and permission issues

2. **Verify Configuration**
   - Confirm workflow file syntax
   - Check secret names and values
   - Validate trigger conditions

3. **Test with Simple Commands**
   - Start with basic comment triggers
   - Gradually add complexity
   - Monitor each step for issues

## Security Considerations

### API Key Management
- Store API keys in GitHub Secrets only
- Rotate API keys regularly
- Monitor API key usage
- Revoke compromised keys immediately

### Access Control
- Use principle of least privilege
- Limit workflow permissions to necessary scopes
- Review and audit access regularly
- Use branch protection rules

### Code Review Process
- Always review AI-generated code
- Test changes in development environment
- Use automated testing and quality checks
- Require human approval for production changes

### Data Privacy
- Be aware of code sent to AI services
- Consider data residency requirements
- Review terms of service for AI providers
- Implement appropriate data handling policies

## Cost Management

### API Usage Optimization
- Set appropriate timeouts to prevent runaway jobs
- Use specific file patterns to limit scope
- Monitor API usage through provider dashboards
- Set up budget alerts if available

### Workflow Efficiency
- Use conditional logic to skip unnecessary runs
- Cache dependencies when possible
- Optimize file patterns and triggers
- Monitor execution time and resource usage

## Support and Resources

### Documentation Links
- [Claude Code Overview](https://docs.claude.com/en/docs/claude-code/overview)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Claude API Documentation](https://docs.anthropic.com/)

### Community Support
- GitHub Discussions for the Claude Code Action repository
- Claude community forums
- GitHub Actions community

### Enterprise Support
- Contact Anthropic for enterprise-specific needs
- Custom deployment options available
- Professional services for large-scale implementations

---

*This documentation is based on the official Claude Code GitHub Actions documentation and is current as of the extraction date. For the most up-to-date information, please refer to the official documentation.*