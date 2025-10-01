import json
import os
import re
from abc import ABC, abstractmethod
from typing import List, Dict, Any
import numpy as np
from scipy.stats import entropy

import config


class BaseDetector(ABC):

    @abstractmethod
    def detect(self, content: str, file_path: str = "", commit_hash: str = "") -> List[Dict[str, Any]]:
        pass


class EntropyDetector(BaseDetector):
    """Detects secrets using entropy analysis."""

    def calculate_entropy(self, text: str) -> float:
        """Calculate Shannon entropy of text"""
        if not text:
            return 0.0
        _, counts = np.unique(list(text), return_counts=True)
        return entropy(counts, base=2)

    def detect(self, content: str, file_path: str = "", commit_hash: str = "") -> List[Dict[str, Any]]:
        """Detect high-entropy strings that may be secrets"""
        findings = []
        lines = content.split('\n')

        min_length = config.MIN_STRING_LENGTH
        entropy_threshold = config.ENTROPY_THRESHOLD

        for line_num, line in enumerate(lines, 1):
            # Skip comments and short lines
            if line.strip().startswith(('#', '//', '/*')) or len(line.strip()) < 10:
                continue

            candidates = []
            # Look for quoted strings and assignment values
            for match in re.finditer(r'["\']([^"\']{12,})["\']|[:=]\s*([A-Za-z0-9+/]{16,})', line):
                candidates.append(match.group(1) or match.group(2))

            for candidate in candidates:
                # Clean and check the string  
                clean = re.sub(r'[_\-\.]', '', candidate)
                if len(clean) >= min_length:
                    ent = self.calculate_entropy(clean)
                    if ent > entropy_threshold:
                        confidence = min(0.9, ent / 6.0)
                        if confidence > 0.4:
                            findings.append({
                                'line_number': line_num,
                                'snippet': line.strip(),
                                'confidence': confidence,
                                'method': 'entropy'
                            })
        return findings


class LLMDetector(BaseDetector):
    """Detects secrets using LLM analysis."""

    def detect(self, content: str, file_path: str = "", commit_hash: str = "") -> List[Dict[str, Any]]:
        """Detect secrets using LLM analysis."""
        llm_config = config.get_llm_config()
        if not llm_config:
            print("Warning: LLM config not found, skipping LLM analysis")
            return []

        try:
            from openai import OpenAI
            client = OpenAI(**llm_config)

            # Truncate content if too long
            analysis_content = content[:config.MAX_CONTENT_LENGTH]

            prompt = f"""Analyze this code for secrets/credentials:
File: {file_path}
Commit: {commit_hash}

```
{analysis_content}
```

Look for API keys, passwords, tokens, private keys, database URLs, and other sensitive data.

For each finding, return JSON with:
- line_content: exact line with the secret
- finding_type: type (api_key, password, token, private_key, etc)
- rationale: why this looks like a secret
- confidence: score 0-1 where 1.0=definitely a real secret, 0.5=might be, 0.1=probably fake/test

Guidelines for confidence:
- 0.9-1.0: Clear real secrets (proper format, realistic values)
- 0.7-0.8: Likely secrets but some uncertainty
- 0.5-0.6: Suspicious strings, could be secrets
- 0.1-0.4: Test data, examples, placeholders

Return JSON array or [] if no secrets found.
"""

            response = client.chat.completions.create(
                model=config.LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=config.LLM_TEMPERATURE,
                max_tokens=config.MAX_TOKENS
            )

            content_resp = response.choices[0].message.content.strip()
            json_start = content_resp.find('[')

            if json_start >= 0:
                # Find the matching closing bracket for the first array
                bracket_count = 0
                json_end = json_start
                for i in range(json_start, len(content_resp)):
                    if content_resp[i] == '[':
                        bracket_count += 1
                    elif content_resp[i] == ']':
                        bracket_count -= 1
                        if bracket_count == 0:
                            json_end = i + 1
                            break

                if json_end > json_start:
                    findings = json.loads(content_resp[json_start:json_end])
                    for f in findings:
                        f['method'] = 'llm'
                    return findings

        except Exception as e:
            print(f"LLM error: {e}")

        return []


class CombinedDetector(BaseDetector):
    """Combines entropy and LLM detection."""

    def __init__(self):
        self.entropy_detector = EntropyDetector()
        self.llm_detector = LLMDetector()

    def detect(self, content: str, file_path: str = "", commit_hash: str = "") -> List[Dict[str, Any]]:
        """Detect secrets using ensemble of methods."""
        entropy_findings = self.entropy_detector.detect(content, file_path, commit_hash)
        llm_findings = self.llm_detector.detect(content, file_path, commit_hash)

        return self._combine_findings(
            entropy_findings, llm_findings, content, file_path, commit_hash
        )

    def _combine_findings(self, entropy_findings: List[Dict], llm_findings: List[Dict],
                         content: str, file_path: str, commit_hash: str) -> List[Dict[str, Any]]:
        """Combine findings from different detection methods."""
        results = []
        content_lines = content.split('\n')

        entropy_weight = 0.4
        llm_weight = 0.6
        ensemble_bonus = 0.2
        single_penalty = 0.8
        min_confidence = 0.4

        # Process entropy findings
        for ef in entropy_findings:
            llm_match = None
            for lf in llm_findings:
                line_content = lf.get('line_content', '')
                if line_content and line_content.strip() in ef['snippet']:
                    llm_match = lf
                    break

            if llm_match:
                # Ensemble detection: combine both methods
                confidence = (ef['confidence'] * entropy_weight +
                            llm_match['confidence'] * llm_weight + ensemble_bonus)
                confidence = min(0.99, confidence)
                rationale = f"Ensemble detection - entropy + LLM: {llm_match.get('rationale', 'detected')}"
                finding_type = llm_match.get('finding_type', 'secret')
            else:
                # Only entropy detection
                confidence = ef['confidence'] * single_penalty
                rationale = "High entropy string detected"
                finding_type = "high_entropy_string"

            if confidence >= min_confidence:
                results.append({
                    'commit_hash': commit_hash,
                    'file_path': file_path,
                    'line_number': ef['line_number'],
                    'snippet': ef['snippet'],
                    'finding_type': finding_type,
                    'rationale': rationale,
                    'confidence': round(confidence, 3)
                })

        # Process LLM findings that weren't matched with entropy
        for lf in llm_findings:
            line_content = lf.get('line_content', '')
            if not any(line_content.strip() in ef['snippet'] for ef in entropy_findings):
                # Find line number
                line_num = 0
                for i, line in enumerate(content_lines, 1):
                    if line_content.strip() in line:
                        line_num = i
                        break

                confidence = lf.get('confidence', 0.5) * single_penalty
                if confidence >= min_confidence:
                    results.append({
                        'commit_hash': commit_hash,
                        'file_path': file_path,
                        'line_number': line_num,
                        'snippet': line_content[:200],
                        'finding_type': lf.get('finding_type', 'secret'),
                        'rationale': f"LLM analysis: {lf.get('rationale', 'detected secret')}",
                        'confidence': round(confidence, 3)
                    })

        return results