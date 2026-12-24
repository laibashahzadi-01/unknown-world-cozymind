CozyMind: Unknown World Multi-Agent Exploration

Autonomous agents built to search an unknown 3D world for hidden objects using the Unknown World Oracle SDK.

Table of Contents

• Overview
• Setup & Installation
• Usage
• Project Structure
• How It Works

Overview

CozyMind coordinates multiple autonomous agents to efficiently explore a 3D environment, triangulate target locations from noisy sensor readings, avoid obstacles and threats, and report discoveries to the Oracle server.

Setup & Installation

1. Install dependencies:bash
python -m pip install -r requirements.txt
Use code with caution.
2. Configure API credentials:
Copy the example configuration file and add your Oracle API key:bash
cp config.example.yaml config.yaml
Use code with caution.
Security Note: Never commit config.yaml to version control.

Usage

• Offline Practice (with 3D visualization):bash
python main.py --steps 100
Use code with caution.
• Official Oracle Stage (resumes progress and reuses active agents):bash
python fast_run.py
Use code with caution.

Project Structure

• agents/explorer.py — Core agent logic handling grid exploration, RANSAC triangulation, obstacle/threat avoidance, and discovery reporting.
• fast_run.py — Official evaluation runner with connection retries, state resumption, and agent reuse.
• main.py — SDK starter runner used for offline practice demos.
• config.example.yaml — Template for API keys and environment settings.
• requirements.txt — Python package dependencies.

How It Works

1. Partitioned Grid Search: The map is divided into a 6×6 grid, and each agent selects a distinct unvisited cell to prevent redundant searching.
2. Sensor Triangulation: Direction vectors collected from multiple positions are combined using RANSAC and least-squares estimation to pinpoint object coordinates while filtering out outlier readings.
3. Local Move Scoring: Each agent evaluates candidate moves based on target proximity, threat distance, and recently visited positions, rejecting any path blocked by reported obstacles.
4. Multi-Agent Coordination: Agents share active tracks in shared memory and broadcast confirmed discoveries via communicate().