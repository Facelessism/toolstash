# Toolstash Command Reference

This reference is generated from the JSON definitions in `commands/`.
Do not edit it manually. Regenerate it with `python3 generate.py`.

## Browser-side commands

### `env`

Inspect a .env file locally for formatting issues, duplicate keys, empty values, and likely exposed secrets.

**Usage**

```bash
toolstash env
```

## `scripts/developer/json_formatter.js`

### `json`

Validate and format a JSON file.

**Usage**

```bash
toolstash json <file> [--minify]
```

## `scripts/github/github_open_issues.py`

### `issues`

List open issues from a GitHub repository.

**Usage**

```bash
toolstash issues <owner/repository>
```

## `scripts/github/github_open_pull_requests.ts`

### `prs`

List open pull requests from a GitHub repository.

**Usage**

```bash
toolstash prs <owner/repository>
```

## `scripts/github/github_repository_stats.js`

### `repo-stats`

Show basic statistics for a GitHub repository.

**Usage**

```bash
toolstash repo-stats <owner/repository>
```

## `scripts/misc/qr_code_generator.js`

### `qr`

Generate a QR code image.

**Usage**

```bash
toolstash qr "<text or URL>"
```

## `scripts/misc/text_file_diff.js`

### `text-diff`

Show added and removed lines between two text files.

**Usage**

```bash
toolstash text-diff <old-file> <new-file>
```

## `scripts/web/web_image_search_downloader.js`

### `images`

Download images matching a search query.

**Usage**

```bash
toolstash images <search query>
```

## `scripts/web/webpage_text_extractor.py`

### `webpage-text`

Extract readable text from a webpage.

**Usage**

```bash
toolstash webpage-text <url>
```
