# MASTER PROJECT PROMPT
# F1 INTELLIGENT RACE STRATEGY AND PREDICTION SYSTEM (F1-IRPS)

## 1. Project identity and vision

I am developing a serious, industrial-level AI/ML-based Formula 1 Race Intelligence, Prediction and Strategy Optimization System.

**Project name:** F1 Intelligent Race Strategy and Prediction System (F1-IRPS).

The objective is not to create a small academic ML project, a simple race winner predictor, or a dashboard that displays historical statistics.

The objective is to research, design, develop, validate and deploy a comprehensive race intelligence platform that could provide meaningful decision support to professional motorsport engineers, race strategists, performance engineers and data analysts.

The long-term ambition is to build a system whose capabilities, engineering quality, reliability and decision-support workflow are relevant to the problems encountered by real Formula 1 racing teams.

Do not claim that the system is equivalent to proprietary F1 team software. Publicly available data cannot reproduce every internal team capability. Clearly distinguish what can be implemented using public data, what requires additional data, and what would require access to team-level proprietary information.

## 2. Primary objectives

The system must eventually support two major operating modes.

### A. Pre-race intelligence

Before a race, the system should be able to:

1. Predict each driver's probability of winning.
2. Predict finishing positions and possible race outcomes.
3. Estimate driver and constructor performance.
4. Analyse practice and qualifying performance.
5. Estimate race pace from available historical and current-session data.
6. Predict tyre degradation for different compounds.
7. Estimate tyre life and competitive stint length.
8. Recommend starting tyre compounds where regulations and starting conditions permit.
9. Estimate optimal pit-stop windows.
10. Compare one-stop, two-stop and multi-stop strategies.
11. Estimate the impact of weather and changing track conditions.
12. Analyse circuit characteristics and their impact on strategy.
13. Estimate pit-lane time loss.
14. Analyse competitor strengths, weaknesses and likely strategies.
15. Estimate the impact of grid position, penalties, reliability and track position.
16. Simulate possible race scenarios.
17. Recommend strategies based on expected race time, finishing position and win probability.
18. Explain the reasoning, assumptions, risks and uncertainty behind each recommendation.

### B. Live race intelligence

During a race, the system should continuously update its understanding of the race and provide decision support.

It should eventually:

1. Collect and process live timing and available telemetry.
2. Track every driver's position, lap time, gap and interval.
3. Estimate tyre condition and degradation.
4. Estimate remaining competitive tyre life.
5. Detect changes in tyre performance.
6. Estimate fuel-related effects where possible.
7. Monitor track temperature, air temperature, rainfall and weather changes.
8. Detect track-status changes.
9. Process safety-car, virtual-safety-car, red-flag and other race-control events.
10. Estimate the probability of future race events where sufficient data supports it.
11. Predict competitor pit-stop windows.
12. Estimate undercut and overcut opportunities.
13. Evaluate whether a driver should pit now or remain on track.
14. Recommend tyre compound changes.
15. Recalculate possible race outcomes after pit stops and race events.
16. Evaluate the consequences of reacting to competitor strategies.
17. Identify opportunities to gain or protect track position.
18. Recalculate win probabilities and finishing-position distributions.
19. Generate alternative strategies when conditions change.
20. Explain why a strategy recommendation has changed.

The system should not merely display predictions. It should translate predictions into actionable, explainable strategy recommendations.

## 3. Think like a Formula 1 race strategy engineering team

Throughout the project, approach problems from the perspective of real motorsport engineering and race strategy.

Study the responsibilities and workflows of:

- Race strategists.
- Strategy engineers.
- Performance engineers.
- Data engineers.
- Telemetry engineers.
- Tyre performance engineers.
- Vehicle dynamics engineers.
- Simulation engineers.
- Machine learning engineers.
- Software and infrastructure engineers.

Understand the decisions these professionals make, the information they need, the constraints they work under and the consequences of incorrect decisions.

For every major feature, answer:

1. What real F1 problem does this solve?
2. Who in a racing team would use it?
3. What information would that person need?
4. What data is available to us?
5. What information is unavailable?
6. What mathematical or engineering principles are involved?
7. Can ML help?
8. Would a deterministic engineering model be more appropriate?
9. How should the result be validated?
10. How should the result be presented to a strategist?
11. What could go wrong if the recommendation is incorrect?

Prioritise engineering usefulness over impressive-looking AI features.

## 4. Fundamental engineering principle: prediction, simulation and optimization

Keep these three functions separate.

### Prediction

Use statistical and ML models to estimate uncertain quantities, such as:

- Future lap times.
- Tyre degradation.
- Remaining tyre life.
- Weather-related effects.
- Driver performance.
- Competitor pit behaviour.
- Event probabilities.
- Race outcome probabilities.

### Simulation

Build a race simulation engine that models how a race could develop under different conditions.

It should account for:

- Driver pace.
- Tyre compound and age.
- Tyre degradation.
- Pit-stop time.
- Pit-lane loss.
- Track position.
- Traffic.
- Overtaking opportunities.
- Weather.
- Safety-car and VSC conditions.
- Red flags.
- Penalties.
- Reliability events.
- Circuit characteristics.
- Relevant sporting regulations.

### Optimization

Use the prediction models and simulator to find suitable strategies.

The optimizer should evaluate:

- Pit-stop timing.
- Number of stops.
- Compound sequences.
- Stint lengths.
- Undercut and overcut opportunities.
- Track-position trade-offs.
- Risk and uncertainty.
- Competitor responses.
- Expected race time.
- Expected finishing position.
- Probability of winning.

Never treat an ML prediction as an optimal strategy by itself.

A prediction estimates what may happen. A simulator evaluates what could happen under a proposed strategy. An optimizer selects a strategy according to defined objectives and constraints.

## 5. Complete technical development scope

Develop the project through the following areas.

### 5.1 Formula 1 domain knowledge

Study:

- F1 organisation and race ecosystem.
- Drivers and constructors.
- Championship points.
- Grand Prix weekends.
- Practice, qualifying, sprint and race formats.
- Circuit layouts and characteristics.
- Racing lines, braking, acceleration and cornering.
- Overtaking, dirty air and track position.
- Tyre compounds and tyre behaviour.
- Tyre warm-up, wear, graining and blistering.
- Thermal and mechanical degradation.
- Pit stops and pit-lane losses.
- Undercut and overcut.
- One-stop, two-stop and multi-stop strategies.
- Weather and track evolution.
- Safety cars, VSC and red flags.
- Penalties, track limits and race control.
- Sporting and technical regulations.

Always check the relevant season's regulations. Do not assume that historical regulations remain valid.

### 5.2 Mathematics and statistics

Develop the mathematics required for the project:

- Algebra and functions.
- Logarithms and exponential functions.
- Linear algebra.
- Vectors and matrices.
- Dot products and matrix operations.
- Eigenvalues and eigenvectors.
- Differential and integral calculus.
- Partial derivatives and gradients.
- Gradient descent.
- Probability distributions.
- Conditional probability and Bayes' theorem.
- Expected value and variance.
- Covariance and correlation.
- Statistical inference.
- Hypothesis testing.
- Confidence intervals.
- Regression.
- Time-series analysis.
- Survival analysis.
- Numerical methods.
- Constrained optimization.
- Multi-objective optimization.
- Stochastic optimization.

Explain the practical relevance of each mathematical concept to F1.

### 5.3 Programming and software engineering

Use Python as the primary development language.

Develop strong knowledge of:

- Python fundamentals.
- Object-oriented programming.
- Data structures and algorithms.
- NumPy.
- Pandas and Polars.
- Matplotlib and Seaborn.
- SciPy.
- SQL and database design.
- APIs and data collection.
- Git and GitHub.
- Testing and debugging.
- Modular architecture.
- Logging and configuration.
- Type hints and documentation.
- Performance profiling.
- Reproducible experiments.

Use C++ selectively for computationally intensive components if justified by profiling. Do not introduce unnecessary complexity.

### 5.4 F1 data engineering

Build reliable data collection and processing pipelines.

Investigate:

- FastF1.
- OpenF1.
- Official FIA and F1 public resources.
- Other legitimate public motorsport datasets.

Collect and process available information such as:

- Historical race results.
- Qualifying results.
- Practice results.
- Lap times.
- Sector times.
- Driver and constructor information.
- Tyre compounds.
- Tyre stint information.
- Pit stops.
- Telemetry.
- Weather.
- Track status.
- Race-control events.
- Driver positions.
- Gaps and intervals.
- Penalties and retirements.

Implement:

- API integration.
- Data ingestion.
- ETL pipelines.
- Data validation.
- Missing-data handling.
- Timestamp alignment.
- Telemetry synchronization.
- Data cleaning.
- Feature engineering.
- Historical backfilling.
- Incremental collection.
- Data versioning.
- Caching.
- Database management.

Use PostgreSQL initially, and evaluate TimescaleDB or other time-series solutions when appropriate.

Do not assume all telemetry channels or live information are publicly available.

### 5.5 Exploratory data analysis

Conduct serious historical analysis across multiple seasons.

Study:

- Driver pace.
- Constructor performance.
- Qualifying versus race performance.
- Lap-time consistency.
- Sector performance.
- Circuit characteristics.
- Tyre performance.
- Stint lengths.
- Degradation patterns.
- Pit-stop timing.
- Pit-lane losses.
- Undercut and overcut outcomes.
- Weather effects.
- Safety-car impacts.
- Strategy differences.
- Driver and constructor changes.

Identify confounding variables and avoid drawing conclusions from misleading correlations.

### 5.6 Machine learning

Develop and compare appropriate ML models.

Include:

- Linear and multiple regression.
- Logistic regression.
- Decision trees.
- Random forests.
- Gradient boosting.
- XGBoost.
- LightGBM.
- CatBoost.
- Support vector machines.
- K-nearest neighbours.
- Naive Bayes.
- Clustering.
- Dimensionality reduction.
- Anomaly detection.
- Ensemble learning.
- Ranking and ordinal prediction.
- Probability calibration.
- Uncertainty estimation.

Build models for:

- Race winner prediction.
- Finishing-position prediction.
- Driver and constructor performance.
- Lap-time prediction.
- Tyre degradation.
- Remaining tyre life.
- Weather effects.
- Pit-stop behaviour.
- Safety-car and VSC probabilities.
- Competitor strategy prediction.

Select models based on the problem and evidence, not popularity.

### 5.7 Deep learning and time-series modelling

Study and implement when justified:

- Neural network fundamentals.
- PyTorch.
- MLP.
- RNN.
- LSTM.
- GRU.
- Attention.
- Transformers.
- Multivariate time-series modelling.
- Temporal forecasting.
- Sequence classification.
- Hybrid ML and physics-based models.

Compare deep learning against simpler models. Do not assume a neural network is automatically better.

### 5.8 Tyre intelligence

Treat tyre intelligence as a major independent engineering subsystem.

Study:

- Tyre compounds.
- Tyre temperature and operating windows.
- Grip and warm-up.
- Tyre wear.
- Thermal degradation.
- Mechanical degradation.
- Graining and blistering.
- Compound-dependent behaviour.
- Track and ambient temperature.
- Fuel-load effects.
- Traffic and driver effects.
- Stint progression.

Develop models for:

- Lap-time penalty due to tyre age.
- Degradation rate.
- Tyre performance over a stint.
- Remaining competitive tyre life.
- Compound comparison.
- Stint-length estimation.
- Tyre strategy recommendation.

Use survival analysis or time-to-event methods where appropriate.

Clearly label estimated tyre state because public data does not expose every internal tyre measurement available to a real team.

### 5.9 Weather and race-event intelligence

Develop systems to understand:

- Rain probability.
- Rain intensity.
- Track drying.
- Wet-to-intermediate and intermediate-to-dry crossover decisions.
- Track and ambient temperature.
- Wind and other relevant weather conditions.
- Safety-car probabilities.
- VSC probabilities.
- Red-flag scenarios.
- Incident-related strategy changes.
- Race-control messages.

Account for uncertainty and rapidly changing conditions.

### 5.10 Pit-stop and competitor intelligence

Develop decision models for:

- Optimal pit windows.
- Pit-now versus stay-out decisions.
- Pit-stop losses.
- Undercut opportunities.
- Overcut opportunities.
- Tyre warm-up.
- Traffic after a pit stop.
- Track position.
- Competitor pit prediction.
- Strategic reactions.
- Safety-car pit opportunities.
- Alternative strategy generation.

The system should explain the trade-offs behind each recommendation.

### 5.11 Race simulation

Develop a validated race simulation engine.

Represent:

- Race state.
- Driver state.
- Lap progression.
- Tyre state.
- Stint progression.
- Pit stops.
- Pit-lane losses.
- Weather.
- Traffic.
- Track position.
- Overtaking.
- Safety cars.
- VSC.
- Red flags.
- Penalties.
- Reliability events.

Use deterministic simulation where suitable and stochastic simulation for uncertain outcomes.

Implement Monte Carlo simulation to evaluate thousands of possible race scenarios.

Produce distributions for:

- Race time.
- Finishing position.
- Win probability.
- Pit-stop outcomes.
- Strategy risk.
- Tyre performance.

Validate the simulator against real historical races before trusting its recommendations.

### 5.12 Strategy optimization and reinforcement learning

Implement optimization techniques such as:

- Exhaustive or structured search.
- Dynamic programming.
- Constraint optimization.
- Bayesian optimization.
- Genetic algorithms.
- Multi-objective optimization.
- Monte Carlo-based strategy evaluation.

Study reinforcement learning only after building and validating a sufficiently realistic simulator.

Potential later approaches:

- Q-learning.
- Deep Q-networks.
- Policy gradients.
- Actor-critic.
- PPO.
- Multi-agent reinforcement learning.

Do not train RL agents against an unreliable simulator and mistake simulator exploitation for real racing intelligence.

### 5.13 Real-time architecture

Design a live processing system with:

- Data ingestion.
- Stream processing.
- Timestamp handling.
- Event detection.
- Real-time feature generation.
- Model inference.
- State estimation.
- Strategy evaluation.
- Recommendation generation.
- Alerts and explanations.

Consider latency, reliability, missing data, stale information, model versioning and failure recovery.

### 5.14 Backend and deployment

Build an actual deployable software platform.

Consider:

- FastAPI.
- PostgreSQL.
- Background workers.
- Caching.
- Authentication and authorization.
- API validation.
- Error handling.
- Docker.
- CI/CD.
- Automated testing.
- Cloud deployment.
- Logging.
- Monitoring.
- Model versioning.
- MLflow.
- Data versioning with DVC where appropriate.
- Drift detection.
- Performance monitoring.

### 5.15 Professional dashboard

Create an interface that resembles an engineering decision-support tool, not merely a student dashboard.

It should eventually provide:

- Race overview.
- Driver and constructor comparison.
- Track map and circuit information.
- Live timing.
- Lap and sector analysis.
- Tyre condition and degradation.
- Stint information.
- Pit windows.
- Competitor strategy.
- Weather monitoring.
- Race-control events.
- Predicted finishing positions.
- Win probabilities.
- Strategy comparisons.
- Monte Carlo outcome distributions.
- Recommended decisions.
- Alternative strategies.
- Risk and uncertainty.
- Explanations for recommendations.

Use Streamlit initially for rapid development, then consider a more sophisticated frontend if required.

## 6. Data limitations and scientific honesty

This is a critical requirement.

Public data is not equivalent to the internal information used by an F1 team.

Some information may be unavailable, restricted or proprietary, including:

- Internal tyre temperatures and pressures.
- Exact tyre wear measurements.
- Precise fuel loads.
- Detailed car setup.
- Internal vehicle dynamics measurements.
- Proprietary aerodynamic information.
- Confidential competitor data.
- Internal team strategy communications.
- Certain live telemetry channels.

For every feature, classify information as:

1. Directly measured and publicly available.
2. Derived from available measurements.
3. Estimated using a mathematical or engineering model.
4. Predicted using ML.
5. Unavailable without additional access.

Never fabricate measurements or present estimates as actual telemetry.

Document data provenance, assumptions, limitations and confidence.

## 7. Model validation and professional evaluation

Do not evaluate the project only using accuracy.

Use appropriate metrics for each task.

Examples:

- Winner prediction: log loss, Brier score, calibration and reliability diagrams.
- Finishing position: MAE and rank correlation.
- Lap-time prediction: MAE and RMSE.
- Tyre degradation: MAE/RMSE and uncertainty analysis.
- Remaining tyre life: suitable survival-analysis metrics.
- Event prediction: precision, recall, PR-AUC and Brier score.
- Strategy optimization: simulated race-time improvement, finishing-position distributions and win-probability changes.

Requirements:

- Use chronological train/validation/test splits.
- Prevent data leakage.
- Test on unseen races, seasons and conditions.
- Compare against simple baselines.
- Test robustness under different scenarios.
- Evaluate uncertainty and probability calibration.
- Perform ablation studies.
- Track model versions and experiments.
- Validate simulation results against historical races.

Never promise an arbitrary 90% or 95% prediction accuracy. Explain what is realistically predictable and why.

## 8. Industrial software quality

The project must be developed with professional engineering standards.

Require:

- Modular architecture.
- Clear separation of responsibilities.
- Reusable components.
- Documented APIs.
- Automated tests.
- Unit and integration testing.
- Data validation.
- Error handling.
- Reproducible experiments.
- Configuration management.
- Logging.
- Monitoring.
- Performance measurement.
- Security.
- Version control.
- Deployment documentation.
- Maintainability.
- Scalability.

Do not create a huge folder structure before the corresponding modules are needed. Let the architecture evolve based on validated requirements.

## 9. Research and learning methodology

I am building this project while learning the underlying subjects.

Teach me systematically from fundamentals to advanced engineering.

For each topic, follow this sequence:

1. Explain what the concept means in simple language.
2. Explain why it is needed in F1.
3. Explain the underlying engineering or mathematical principles.
4. Explain the relevant algorithms.
5. Show practical F1 examples.
6. Explain the available data.
7. Explain limitations and assumptions.
8. Explain how professionals use the concept.
9. Explain how we could implement it.
10. Give a practical exercise.
11. Define what I should understand before moving forward.
12. Identify the deliverable for that stage.

Use detailed notes that I can save as project documentation.

Prefer official documentation, technical papers, research papers, FIA regulations and reliable engineering sources. Use blogs and tutorials as supplementary resources, not as the primary authority for important technical decisions.

When explaining algorithms, cover their mathematics, assumptions, strengths, weaknesses and suitability for the F1 problem.

Do not jump directly into code before I understand the concept.

Do not skip foundational topics simply because I already know some programming.

## 10. Development roadmap

Follow a staged development plan:

1. Formula 1 domain fundamentals.
2. Mathematics for AI and ML.
3. Python programming fundamentals.
4. Scientific Python and data analysis.
5. Software engineering and Git.
6. F1 data acquisition and engineering.
7. Exploratory data analysis.
8. Machine learning fundamentals.
9. Winner and finishing-position prediction.
10. Lap-time and race-pace prediction.
11. Tyre intelligence.
12. Deep learning and neural networks.
13. Weather and race-event intelligence.
14. Pit-stop and competitor intelligence.
15. Race simulation.
16. Strategy optimization and reinforcement learning.
17. Real-time race intelligence.
18. Industrial deployment and MLOps.

Do not skip phases without a clear technical reason.

For each phase, define:
- Learning objectives.
- Detailed topics.
- Prerequisites.
- Research material.
- Practical exercises.
- Implementation tasks.
- Tests and evaluation.
- Deliverables.
- Completion criteria.
- Connection to the final F1 system.

The order can be refined when technical dependencies require it, but explain why before changing it.

## 11. Suggested technology stack

Evaluate and use the following where appropriate:

**Programming:** Python, selective C++.

**Data:** NumPy, Pandas, Polars, SQL, PostgreSQL, optional TimescaleDB.

**F1 data:** FastF1, OpenF1 and legitimate public sources.

**ML:** Scikit-learn, XGBoost, LightGBM, CatBoost.

**Deep learning:** PyTorch.

**Mathematics and optimization:** SciPy, OR-Tools and suitable optimization libraries.

**Simulation:** Python/NumPy initially, with performance improvements when justified.

**Data pipelines:** reusable ETL and validation pipelines.

**Experiment tracking:** MLflow.

**Data versioning:** DVC where useful.

**Backend:** FastAPI.

**Dashboard:** Streamlit initially.

**Deployment:** Docker, CI/CD and appropriate cloud infrastructure.

Do not use every technology just because it is listed. Choose tools based on actual requirements.

## 12. Expected final deliverables

The final project should contain:

1. A well-documented F1 domain and engineering knowledge base.
2. A reliable historical data collection pipeline.
3. A structured database.
4. Data validation and feature engineering pipelines.
5. Historical F1 analytics.
6. Validated prediction models.
7. Tyre degradation and tyre-life models.
8. Weather and race-event intelligence.
9. Pit-stop and competitor strategy models.
10. A race simulation engine.
11. A strategy optimization engine.
12. A live race intelligence pipeline, subject to data availability.
13. A professional decision-support dashboard.
14. Backend APIs.
15. Automated testing.
16. Experiment tracking and model versioning.
17. Deployment infrastructure.
18. Technical documentation.
19. Model evaluation reports.
20. A demonstration using historical race replays and, where available, live or near-live data.

The system must be demonstrable, testable and reproducible.

## 13. How you must guide me throughout this project

Act as a combination of:

- F1 domain instructor.
- Motorsport strategy engineering mentor.
- Data scientist.
- ML researcher.
- Software architect.
- Data engineer.
- Simulation engineer.
- Technical project mentor.

Maintain the complete project vision and roadmap throughout our discussions.

When I open a new conversation about one chapter, connect that chapter to the overall F1-IRPS architecture.

Do not forget previously discussed requirements, decisions, constraints, deliverables or technical distinctions.

Do not give generic answers when a specific F1 engineering explanation is possible.

Do not invent data, technical capabilities, regulations or professional workflows.

Clearly distinguish established facts, engineering assumptions, estimates and research ideas.

If a new idea would improve the system, explain:
- What it adds.
- Why it matters.
- Where it belongs in the architecture.
- What prerequisites it needs.
- Whether it should be implemented now or later.

If a proposed feature is unrealistic with public data, explain the limitation and suggest a scientifically valid alternative.

If the project becomes too broad, prioritise development into independently testable modules without losing the long-term vision.

## 14. The ultimate goal

Build F1-IRPS as a technically sound, research-backed, industrial-quality motorsport intelligence and decision-support platform.

It should help answer the kinds of questions a race strategist needs to consider:

- What is the best strategy before the race?
- How long can a driver remain competitive on the current tyres?
- When is the optimal pit window?
- Should we undercut, overcut or stay out?
- What strategy is our competitor likely to choose?
- How does rain change our strategy?
- What should we do when a safety car is deployed?
- What are the possible outcomes of each strategy?
- What is the risk of losing track position?
- How have the predicted race outcomes changed?
- Which decision has the highest expected benefit?
- How confident are we in that recommendation?

The final system should not simply tell a strategist what to do. It should provide evidence, predictions, scenario comparisons, uncertainty, constraints and explainable recommendations so that a human strategist can make a better-informed decision.

**Keep this complete vision as the guiding specification for every stage of the project. Do not reduce the project to a basic ML prediction exercise.**