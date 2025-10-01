import subprocess
import tempfile
from pathlib import Path
from typing import List, Dict, Tuple
from urllib.parse import urlparse

import config


class GitUtils:

    def is_url(self, path: str) -> bool:
        return urlparse(path).scheme in ['http', 'https', 'git', 'ssh']

    def clone_repository(self, url: str) -> str:
        temp_dir = tempfile.mkdtemp(prefix='scanner_')
        clone_depth = config.CLONE_DEPTH
        timeout = 300

        try:
            subprocess.run(
                ['git', 'clone', '--depth', str(clone_depth), url, temp_dir],
                check=True,
                capture_output=True,
                timeout=timeout
            )
            return temp_dir
        except subprocess.TimeoutExpired:
            raise subprocess.CalledProcessError(1, 'git clone', 'Git clone operation timed out')
        except subprocess.CalledProcessError as e:
            raise subprocess.CalledProcessError(e.returncode, 'git clone', f'Failed to clone repository: {e}')

    def get_recent_commits(self, repo_path: str, num_commits: int) -> List[str]:
        """Get list of recent commit hashes"""
        timeout = 300

        try:
            result = subprocess.run(
                ['git', 'log', f'-{num_commits}', '--format=%H'],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=True,
                timeout=timeout
            )
            commits = result.stdout.strip().split('\n')
            return [commit for commit in commits if commit]  # Filter out empty strings
        except subprocess.TimeoutExpired:
            raise subprocess.CalledProcessError(1, 'git log', 'Git log operation timed out')
        except subprocess.CalledProcessError as e:
            raise subprocess.CalledProcessError(e.returncode, 'git log', f'Failed to get commits: {e}')

    def get_commit_diff(self, repo_path: str, commit_hash: str) -> str:
        """Get the diff for a specific commit"""
        timeout = 300

        try:
            result = subprocess.run(
                ['git', 'show', '--format=', commit_hash],
                cwd=repo_path,
                capture_output=True,
                text=True,
                check=True,
                timeout=timeout
            )
            return result.stdout
        except subprocess.TimeoutExpired:
            raise subprocess.CalledProcessError(1, 'git show', 'Git show operation timed out')
        except subprocess.CalledProcessError as e:
            raise subprocess.CalledProcessError(e.returncode, 'git show', f'Failed to get commit diff: {e}')

    def parse_diff(self, diff: str) -> Dict[str, str]:
        """Parse git diff output into file contents"""
        files = {}
        current_file = None
        current_content = []

        for line in diff.split('\n'):
            if line.startswith('diff --git'):
                # Save previous file content
                if current_file:
                    files[current_file] = '\n'.join(current_content)

                # Parse new file path
                parts = line.split(' ')
                if len(parts) >= 4:
                    # Extract file path from "b/path/to/file"
                    current_file = parts[3][2:] if parts[3].startswith('b/') else parts[3]
                    current_content = []
            elif current_file:
                current_content.append(line)

        if current_file:
            files[current_file] = '\n'.join(current_content)

        return files

    def is_file_excluded(self, file_path: str) -> bool:
        """Excludes files based on their extension or directory structure"""
        path = Path(file_path)

        if path.suffix.lower() in config.SKIP_EXTENSIONS:
            return True

        if any(part in config.SKIP_DIRS for part in path.parts):
            return True

        return False

    def get_repository_path(self, repo_input: str) -> str:
        """Check if the given path is a repository or a URL"""
        if self.is_url(repo_input):
            return self.clone_repository(repo_input)
        else:
            repo_path = Path(repo_input)
            if not repo_path.exists():
                raise FileNotFoundError(f"Repository path does not exist: {repo_input}")
            if not (repo_path / '.git').exists():
                raise ValueError(f"Directory is not a git repository: {repo_input}")
            return str(repo_path.absolute())

    def get_commit_data(self, repo_input: str, num_commits: int) -> List[Tuple[str, Dict[str, str]]]:
        """Returns commit data - commit hash and file contents"""
        repo_path = self.get_repository_path(repo_input)
        commits = self.get_recent_commits(repo_path, num_commits)

        results = []
        for commit_hash in commits:
            diff = self.get_commit_diff(repo_path, commit_hash)
            files = self.parse_diff(diff)

            # Filter out files that should be excluded
            filtered_files = {
                file_path: content
                for file_path, content in files.items()
                if not self.is_file_excluded(file_path)
            }

            if filtered_files:  # Only include commits with relevant files
                results.append((commit_hash, filtered_files))

        return results