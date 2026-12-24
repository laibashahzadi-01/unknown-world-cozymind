Technical Report: CozyMind

Team Members:Laiba Shahzadi & Shanzah Sagheer 
Instructor: Abdullah Bajwa 

1. System Architecture

The runner retrieves environment observations from the Unknown World Oracle server at each tick. agents/explorer.py processes these observations to select one optimal action per agent, and all actions are batched into a single step request. Once an object's position is estimated with sufficient confidence, it is submitted via report_discovery.

2. Algorithms & Design Rationale

• Grid-Based Exploration with Distinct Targets: Dividing the map into a 6×6 grid and assigning separate unvisited cells to each agent ensures broad coverage with low computational overhead and minimal duplicate searching.
• RANSAC with Least-Squares Triangulation: Identifies 3D intersection points supported by a consensus of sensor direction rays. This approach discards noisy/inconsistent readings and requires no prior knowledge of sensor range.
• Local Move Scoring with Obstacle & Threat Penalties: Evaluates immediate neighbor moves using partial local observations rather than relying on a global path planner (such as A*), allowing fast reaction to dynamic threats.

3. Multi-Agent Coordination

Agents operate within a single process, sharing sensor rays, candidate tracks, and target assignments directly in memory. Upon reporting a target, agents also invoke communicate() to synchronize discovery states.

4. Official Oracle Evaluation Results


Stage	Discovered	Steps	Agents Destroyed	Code Version / Notes

Easy
	         8/8	   313	  [Fill]	[Fill runner & code version]
Moderate
	         6/8   	   500 	  [Fill]	[Fill runner & code version]
Intermediate
           	6/8 	   500	    0	     Pairwise triangulation
Hard
        	1/8	       500	    1        Pairwise triangulation
Expert
	        8/8	       160	    0	     RANSAC triangulation


5. Engineering Challenges & Debugging

• Network Instability: Server timeouts and dropped connections interrupted long runs; resolved by implementing automatic retries and state resumption in fast_run.py.
• Inaccurate Signal-Strength Distance: Estimating object distance from signal strength produced errors between 8 and 39 units; replaced with multi-position geometric triangulation.
• Agent Registration Overhead: Restarting scripts previously spawned duplicate agents; updated the runner to detect and reuse living agents.
• Step Latency: Running 4 agents averaged approximately 29 seconds per step due to server communication overhead.
• Track Fragmentation on Hard Stage (1/8): Greedy pairwise matching fragmented readings into over 50 separate tracks; replacing pairwise matching with RANSAC across all recent rays improved Expert stage performance to 8/8 in 160 steps.
• Unreachable Target Loops: Agents previously circled unreachable estimates indefinitely; added attempt counters to abandon stalled targets.

6. Limitations & Future Improvements

• No Global Path Planning: Local move scoring can struggle around complex concave obstacles; integrating A* or D* Lite on discovered obstacle maps would improve navigation.
• Static Target Assumption: Only recent readings are retained without velocity modeling, limiting accuracy on moving targets.
• Simulation & Benchmarking: Building an internal 3D simulator and running systematic benchmarks across randomized maps remain future work.

7. AI Development Disclosure

Claude (Anthropic) generated the initial implementations of agents/explorer.py, fast_run.py, the README, and the initial report draft using a simplified replica of the demo rules for local testing. The team executed all official Oracle runs, collected execution logs for debugging, and refined the system parameters. [Add any additional tools or manual code modifications made by the team.]
