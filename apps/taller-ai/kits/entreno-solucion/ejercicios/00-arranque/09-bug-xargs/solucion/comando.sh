find subidas -type f -name '*.mp4' -print0 | xargs -0 wc -c | tail -n 1
