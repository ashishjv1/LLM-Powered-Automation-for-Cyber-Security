# Simple Secrets Scanner

A hybrid secrets detection tool that combines entropy-based analysis and LLM-powered detection to identify API keys, tokens, passwords, and other sensitive credentials in Git commit history.

To run the scanner, you need to provide an LLM API key. By default, it uses [OpenRouter](https://openrouter.ai/) platform with the "deepseek/deepseek-chat-v3.1:free" model. You can generate your API key after signing up at [OpenRouter](https://openrouter.ai/).

**Note**: The scanner is compatible with any OpenAI-compatible API (OpenRouter, OpenAI, Anthropic, local models, etc.). You can configure the `LLM_BASE_URL` and `LLM_MODEL` in `src/config.py` to use different providers.

## How It Works

The scanner uses a **dual-detection approach** that combines two complementary methods:

### 1. Entropy-Based Detection

This method identifies secrets through mathematical analysis of string randomness using Shannon entropy:

- **Algorithm**: Calculates entropy for candidate strings using the formula: `H(X) = -Σ P(xi) * log2(P(xi))`
- **Process**:
  1. Extracts candidate strings from code (quoted strings, assignment values)
  2. Removes common separators (underscores, hyphens, dots)
  3. Calculates Shannon entropy of character distribution
  4. Flags strings exceeding threshold (default: 4.0 bits)
- **Confidence Calculation**: `min(0.9, entropy / 6.0)` - normalized to 0-1 scale (divided by 6.0 because Shannon entropy maxes at ~6 bits for base64/random strings, capped at 0.9 to allow ensemble scoring to increase confidence)

### 2. LLM-Powered Detection

This method uses AI to understand code context and identify secrets semantically:

- **Process**:
  1. Sends code snippets to LLM with structured prompt
  2. LLM analyzes context, patterns, and naming conventions
  3. Returns findings with type classification and rationale
- **Confidence Scoring**: LLM assigns 0-1 scores based on:
  - 0.9-1.0: Clear real secrets (proper format, realistic values)
  - 0.7-0.8: Likely secrets with some uncertainty
  - 0.5-0.6: Suspicious strings that could be secrets
  - 0.1-0.4: Test data, examples, placeholders

### 3. Ensemble Scoring

The scanner combines both methods using a weighted ensemble approach:

- **When both methods detect the same secret**:
  - Combined score: `(entropy_confidence × 0.4) + (llm_confidence × 0.6) + 0.2 bonus`
  - Ensemble bonus (+0.2) rewards agreement between methods
  - Maximum confidence capped at 0.99
  - Rationale includes both detection methods

- **When only entropy detects**:
  - Applied penalty: `entropy_confidence × 0.8`
  - Classified as "high_entropy_string"
  - Lower confidence reflects single-method detection

- **When only LLM detects**:
  - Applied penalty: `llm_confidence × 0.8`
  - Uses LLM's classification and rationale
  - Indicates semantic pattern without high entropy

- **Filtering**: Findings below minimum confidence threshold (0.4) are excluded

This ensemble approach balances false positives and false negatives by requiring higher confidence when methods disagree.

## Usage

### Set API key for AI detection
```bash
export API_KEY=your-key
```

### Run scanner
```bash
# Install dependencies
pip install -r requirements.txt

# Scan local repo
python src/main.py --repo /path/to/repo --commits 10

# Scan remote repo
python src/main.py --repo https://github.com/user/repo.git --commits 5
```

### Alternitively, build with pipx and run the scanner from the command line

```bash
pipx install .
```

```bash
scan --repo /path/to/repo --commits 10
```

### Output

Generates `report.json` with findings containing:
- `commit_hash`: Git commit hash
- `file_path`: File path
- `line_number`: Line number
- `snippet`: Code snippet
- `finding_type`: Type of secret (e.g., `api_key`, `password`, `token`, `high_entropy_string`)
- `rationale`: Detection explanation from LLM or method used
- `confidence`: Single unified confidence score (0-1) from ensemble scoring

## Future Enhancements

### Regex-Based Detection
- **Pattern matching**: Add predefined regex patterns for known secret formats
- **Examples**: AWS keys (`AKIA[0-9A-Z]{16}`), GitHub tokens (`ghp_[a-zA-Z0-9]{36}`), Slack tokens, etc.

