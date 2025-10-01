import json
from pathlib import Path
from typing import List, Dict, Any
from collections import Counter

class ReportGenerator:

    def generate_report(self, repository: str, commits_scanned: int,
                       findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        report = {}

        report['scan_summary'] = self._generate_summary(repository, commits_scanned, findings)
        report['findings'] = findings
        report['statistics'] = self._generate_statistics(findings)

        return report

    def _generate_summary(self, repository: str,
                          commits_scanned: int,
                         findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            'repository': repository,
            'commits_scanned': commits_scanned,
            'total_findings': len(findings),
            'high_confidence_findings': len([f for f in findings if f.get('confidence', 0) > 0.8]),
            'medium_confidence_findings': len([f for f in findings if 0.5 < f.get('confidence', 0) <= 0.8]),
            'low_confidence_findings': len([f for f in findings if f.get('confidence', 0) <= 0.5])
        }

    def _generate_statistics(self, findings: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not findings:
            return {
                'findings_by_type': {},
                'findings_by_method': {},
                'findings_by_confidence': {},
                'files_with_findings': 0
            }

        finding_types = Counter(f.get('finding_type', 'unknown') for f in findings)

        # Count by detection method
        methods = []
        for f in findings:
            rationale = f.get('rationale', '')
            if 'Ensemble detection' in rationale:
                methods.append('ensemble')
            elif 'LLM analysis' in rationale:
                methods.append('llm_only')
            elif 'High entropy' in rationale:
                methods.append('entropy_only')
            else:
                methods.append('unknown')
        method_counts = Counter(methods)

        # Count by confidence ranges
        confidence_ranges = {
            'high (>0.8)': 0,
            'medium (0.5-0.8)': 0,
            'low (≤0.5)': 0
        }
        for f in findings:
            confidence = f.get('confidence', 0)
            if confidence > 0.8:
                confidence_ranges['high (>0.8)'] += 1
            elif confidence > 0.5:
                confidence_ranges['medium (0.5-0.8)'] += 1
            else:
                confidence_ranges['low (≤0.5)'] += 1

        # Count unique files with findings
        unique_files = set(f.get('file_path', '') for f in findings)
        unique_files.discard('')  # Remove empty file paths

        return {
            'findings_by_type': dict(finding_types),
            'findings_by_method': dict(method_counts),
            'findings_by_confidence': confidence_ranges,
            'files_with_findings': len(unique_files)
        }

    def save_report(self, report: Dict[str, Any], output_path: str) -> None:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    def print_summary(self, report: Dict[str, Any]) -> None:
        summary = report.get('scan_summary', {})
        findings = report.get('findings', [])
        stats = report.get('statistics', {})

        print(f"\nScan complete!")

        if findings:
            print(f"\nConfidence distribution:")
            print(f"  High confidence (>0.8): {summary.get('high_confidence_findings', 0)}")
            print(f"  Medium confidence (0.5-0.8): {summary.get('medium_confidence_findings', 0)}")
            print(f"  Low confidence (≤0.5): {summary.get('low_confidence_findings', 0)}")

            findings_by_type = stats.get('findings_by_type', {})
            if findings_by_type:
                print(f"\nFindings by type:")
                for finding_type, count in findings_by_type.items():
                    print(f"  {finding_type}: {count}")

            # Print detection method statistics
            method_stats = stats.get('findings_by_method', {})
            if method_stats:
                print(f"\nDetection methods:")
                for method, count in method_stats.items():
                    print(f"  {method}: {count}")
