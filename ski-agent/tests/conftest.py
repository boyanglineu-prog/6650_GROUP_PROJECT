import os
import sys

# `import ski_agent` from src/ when pytest runs in ski-agent/
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
