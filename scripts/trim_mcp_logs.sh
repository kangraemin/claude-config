#!/bin/zsh
# Claude CLI가 ait-console MCP 토큰 확인 debug 줄을 세션마다 계속 쌓아 디스크를 채운다(11/17~19, 시간당 ~1GB).
# 열린 파일이라 지우지 않고 비운다. 하루 지난 로그는 지운다.
D=~/Library/Caches/claude-cli-nodejs
find $D -path '*mcp-logs*' -type f -size +2M -exec sh -c ': > "$1"' _ {} \;
find $D -path '*mcp-logs*' -type f -mtime +1 -delete
