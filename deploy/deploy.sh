#!/usr/bin/env bash
# Copy the code to a Linux server with Docker and (re)start the stack. Run from the repo root:
#   VM=user@host ./deploy/deploy.sh    # default host: the "trustmap" alias in ~/.ssh/config
# The server keeps its own ~/trustmap/.env (see .env.example); it is never copied or deleted.
set -euo pipefail
VM="${VM:-trustmap}"

rsync -az --delete \
  --exclude .venv --exclude __pycache__ --exclude .pytest_cache \
  --exclude 'app/node_modules' --exclude 'mobile' --exclude .env --exclude '*.db' \
  --exclude /.git --exclude /docs --exclude /.claude --exclude '/*.md' --exclude '/*.pdf' --exclude /guide-img --exclude /images \
  ./ "$VM:~/trustmap/"

ssh "$VM" 'cd ~/trustmap && sudo docker compose up -d --build && sudo docker compose ps'
