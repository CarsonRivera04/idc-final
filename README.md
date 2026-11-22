# Right-of-Way
## Getting Started
### 1. Create a Virtual Environment
```bash
python -m venv venv
```
**OR**
```bash
python3 -m venv venv
```
### 2. Activate the Virtual Environment
**macOS / Linux:**
```bash
source venv/bin/activate
```
**Windows (Command Prompt):**
```cmd
venv\Scripts\activate
```
**Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```
### 3. Install Dependencies
```bash
pip install -r requirements.txt
```
### 4. Build Manhattan Walking Nodes and Edges 
```bash
python src/graph/build_graph.py
```