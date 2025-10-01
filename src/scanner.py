import config
from detectors import CombinedDetector
from git_operations import GitUtils
from report_generator import ReportGenerator


class Scanner:

    def __init__(self):
        self.detector = CombinedDetector()
        self.git_utils = GitUtils()
        self.report_gen = ReportGenerator()

    def parse_arguments(self, args):
        parsed = {
            'repo': None,
            'commits': config.DEFAULT_COMMITS,
            'output': config.OUTPUT_FILE,
            'help': False
        }

        if not args or '--help' in args or '-h' in args:
            parsed['help'] = True
            return parsed

        i = 0
        while i < len(args):
            arg = args[i]
            if arg == '--repo' and i + 1 < len(args):
                parsed['repo'] = args[i + 1]
                i += 2
            elif arg == '--commits' and i + 1 < len(args):
                try:
                    parsed['commits'] = int(args[i + 1])
                except ValueError:
                    print(f"Warning: Invalid commits value '{args[i + 1]}', using default")
                i += 2
            elif arg == '--output' and i + 1 < len(args):
                parsed['output'] = args[i + 1]
                i += 2
            else:
                i += 1

        return parsed

    def print_usage(self):
        """Print usage info."""
        print("Usage: python scanner.py --repo <path|url> [options]")
        print("\nOptions:")
        print("  --repo <path|url>    Repository path or URL (required)")
        print("  --commits <number>   Number of commits to scan (default: 10)")
        print("  --output <file>      Output file (default: report.json)")
        print("  --help, -h           Show this help")

    def scan_repository(self, repo_input, num_commits):
        print(f"Scanning {repo_input} - last {num_commits} commits...")

        try:
            commit_data = self.git_utils.get_commit_data(repo_input, num_commits)
            all_findings = []

            for commit_hash, files in commit_data:
                print(f"Scanning {commit_hash[:8]}... ({len(files)} files)")

                for file_path, file_content in files.items():
                    if not file_content.strip():  # Skip empty files
                        continue

                    findings = self.detector.detect(file_content, file_path, commit_hash)
                    all_findings.extend(findings)

            return all_findings

        except Exception as e:
            print(f"Error during scanning: {e}")
            return []

    def run(self, args):
        parsed_args = self.parse_arguments(args)

        if parsed_args['help']:
            self.print_usage()
            return

        if not parsed_args['repo']:
            print("Error: --repo is required")
            self.print_usage()
            return

        try:
            findings = self.scan_repository(parsed_args['repo'], parsed_args['commits'])

            if findings:
                report = self.report_gen.generate_report(
                    parsed_args['repo'],
                    parsed_args['commits'],
                    findings
                )

                self.report_gen.save_report(report, parsed_args['output'])

                self.report_gen.print_summary(report)
                print(f"\nReport saved to: {parsed_args['output']}")
            else:
                print("Nothing suspicious found")

        except Exception as e:
            print(f"Scanner error: {e}")
            return 1

        return 0
