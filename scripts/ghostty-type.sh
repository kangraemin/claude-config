#!/bin/bash
# Ghostty 탭(이름 일치)의 터미널에 텍스트를 붙여넣고 Enter 를 보낸다.
# usage: ghostty-type.sh <tab-name> <text>
osascript - "$1" "$2" <<'AS'
on run argv
  set tabName to item 1 of argv
  set txt to item 2 of argv
  tell application "Ghostty"
    repeat with w in windows
      repeat with t in tabs of w
        if (name of t) contains tabName then
          set term to item 1 of terminals of t
          input text txt to term
          delay 0.3
          send key "enter" to term
          return "sent to " & (name of t)
        end if
      end repeat
    end repeat
  end tell
  return "tab not found: " & tabName
end run
AS
