#!/usr/bin/env bash
# Copy the code to the Azure VM and (re)start the stack. Run from the repo root:
#   ./deploy/deploy.sh                 # uses the "trustmap" host alias from ~/.ssh/config
#   VM=azureuser@host ./deploy/deploy.sh
# The VM keeps its own ~/trustmap/.env (DOMAIN, SERVER_SECRET); it is never copied or deleted.
set -euo pipefail
VM="${VM:-trustmap}"

rsync -az --delete \
  --exclude .venv --exclude __pycache__ --exclude .pytest_cache \
  --exclude 'app/node_modules' --exclude 'mobile' --exclude .env --exclude '*.db' \
  --exclude /.git --exclude /docs --exclude /scammap --exclude /.claude --exclude '/*.md' --exclude '/*.pdf' --exclude /guide-img --exclude /images \
  ./ "$VM:~/trustmap/"

ssh "$VM" 'cd ~/trustmap && sudo docker compose up -d --build && sudo docker compose ps'
