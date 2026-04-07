# ⚡ Nexus Quant Engine: High-Frequency Multi-Process Algorithmic Trading System

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen.svg?style=flat-square)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](#)
[![Powered By: Google Antigravity](https://img.shields.io/badge/Orchestrated_By-Google_Antigravity-8A2BE2?style=flat-square)](#)

A low-latency algorithmic trading system integrated with MetaTrader 5 that executes vectorized quantitative strategies in real-time. By leveraging a multi-process architecture to bypass the Python GIL and ZeroMQ for non-blocking message passing, this engine guarantees high-throughput performance and rigorous risk-management for quantitative economic models.

## 🎯 The "Why" (Strategic Vision)

In modern financial markets and quantitative economics, latency is friction and single-threaded processing is a bottleneck. I built this platform because analyzing economic models and backtesting statistical arbitrages (like Pairs Trading) requires more than just analytical rigor—it demands resilient, performance-oriented systems engineering. 

For the **Erasmus QEM (Quantitative Economics Models)** and top-tier engineering mandates, this project demonstrates an intersectional competency: the ability to design sophisticated, mathematical market strategies (leveraging NumPy for vectorization) and implement them within robust software architectures capable of real-world deployment.

## 🧠 Agentic Architecture (The Antigravity Flex)

This system was systematically engineered and orchestrated in collaboration with the **Google Antigravity** agentic platform. I fundamentally shifted my role from a solitary programmer to a true software orchestrator, acting as "Mission Control" over an autonomous code-generation and testing pipeline. 

- **Autonomous Generation:** Guided Antigravity sub-agents to scaffold highly-concurrent, multi-process Python architectures and robust C++ integrations.
- **Agentic Iteration:** Supervised the flow of real-time design, code iteration, and logic verification for decoupled UI and order execution threads via ZeroMQ.
- **Architectural Management:** Rather than manually tracing infinite edge-cases, I utilized the AI to validate race conditions and memory constraints, freeing me to focus exclusively on economic logic, quantitative modeling, and high-level system design. 

## ✨ Core Features

*   **Multi-Process Python Engine:** Bypasses python's Global Interpreter Lock (GIL) to segregate computationally expensive quantitative modeling from network operations and the UI thread.
*   **Vectorized Strategy Execution:** Implements complex *Pairs Trading* and *Trend Following* algorithms utilizing `NumPy`, achieving highly-optimized array operations natively compiled in C.
*   **Zero-Latency Messaging:** Uses `ZeroMQ` (PUB/SUB and REQ/REP architectures) for non-blocking telemetry and order propagation between the analytics backbone and MetaTrader 5.
*   **Deterministic Risk Management:** Employs absolute, server-side take-profit (TP) and stop-loss (SL) injection to eliminate network vulnerability lag during market volatility.
*   **Reactive Telemetry Dashboard:** A completely asynchronous, non-blocking `PyQt6` graphical UI featuring live `PyQtGraph` plotting that displays moving averages, equity curves, and PnL metrics smoothly on standard hardware.

## 🚀 Quick Start / Setup

Ensure you have Python 3.10+ and an active MetaTrader 5 terminal available. 

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/nexus-quant-engine.git
cd nexus-quant-engine

# 2. Create the virtual environment and install dependencies
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. Launch the engine (initiates zeroMQ sub-processes automatically)
python main.py
