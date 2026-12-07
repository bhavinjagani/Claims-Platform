#!/usr/bin/env zsh
set -e
cd "$(dirname "$0")/.."
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
npm --prefix frontend install
cd backend
python create_admin.py analyst password --name "Claims Analyst"
python import_files.py ../data/*.csv
cd ..
echo "Setup complete. Start backend: cd backend && source .venv/bin/activate && uvicorn app.main:app --reload"
echo "Start frontend: cd frontend && npm run dev"
