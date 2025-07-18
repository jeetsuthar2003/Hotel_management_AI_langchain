import time
import logging
from contextlib import contextmanager
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

# Create a specific logger for timing
timing_logger = logging.getLogger("timing")
timing_logger.setLevel(logging.INFO)

# Create console handler if not already exists
if not timing_logger.handlers:
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(formatter)
    timing_logger.addHandler(console_handler)
    timing_logger.propagate = False

@dataclass
class TimingMetrics:
    """Class to store timing metrics for a request"""
    request_start: float = 0.0
    agent_start: float = 0.0
    agent_end: float = 0.0
    tool_invocations: Dict[str, Dict[str, float]] = field(default_factory=dict)
    request_end: float = 0.0
    
    @property
    def total_time(self) -> float:
        """Total request processing time in seconds"""
        return self.request_end - self.request_start
    
    @property
    def agent_time(self) -> float:
        """Total agent processing time in seconds"""
        if self.agent_start == 0.0 or self.agent_end == 0.0:
            return 0.0
        return self.agent_end - self.agent_start
    
    @property
    def total_tool_time(self) -> float:
        """Total time spent in tool invocations"""
        total = 0.0
        for tool_data in self.tool_invocations.values():
            if 'start' in tool_data and 'end' in tool_data:
                total += tool_data['end'] - tool_data['start']
        return total
    
    @property 
    def llm_time(self) -> float:
        """Estimated LLM time (agent time minus tool time)"""
        return max(0.0, self.agent_time - self.total_tool_time)

# Global timing metrics storage (per request)
_current_metrics: Optional[TimingMetrics] = None

def start_request_timing() -> TimingMetrics:
    """Start timing for a new request"""
    global _current_metrics
    _current_metrics = TimingMetrics()
    _current_metrics.request_start = time.perf_counter()
    return _current_metrics

def end_request_timing() -> Optional[TimingMetrics]:
    """End timing for the current request"""
    global _current_metrics
    if _current_metrics:
        _current_metrics.request_end = time.perf_counter()
    return _current_metrics

def get_current_metrics() -> Optional[TimingMetrics]:
    """Get current timing metrics"""
    return _current_metrics

@contextmanager
def time_llm_call():
    """Context manager to time LLM calls (deprecated - using agent timing)"""
    # This is now captured as part of agent execution timing
    yield

@contextmanager
def time_agent_execution():
    """Context manager to time agent execution"""
    global _current_metrics
    if _current_metrics:
        _current_metrics.agent_start = time.perf_counter()
    try:
        yield
    finally:
        if _current_metrics:
            _current_metrics.agent_end = time.perf_counter()

@contextmanager
def time_tool_call(tool_name: str):
    """Context manager to time individual tool calls"""
    global _current_metrics
    start_time = time.perf_counter()
    if _current_metrics:
        if tool_name not in _current_metrics.tool_invocations:
            _current_metrics.tool_invocations[tool_name] = {}
        _current_metrics.tool_invocations[tool_name]['start'] = start_time
    
    try:
        yield
    finally:
        end_time = time.perf_counter()
        if _current_metrics and tool_name in _current_metrics.tool_invocations:
            _current_metrics.tool_invocations[tool_name]['end'] = end_time

def log_timing_summary(conci_id: str, message: str, response: str):
    """Log a comprehensive timing summary"""
    global _current_metrics
    if not _current_metrics:
        return
    
    # Calculate times
    total_time = _current_metrics.total_time
    agent_time = _current_metrics.agent_time
    total_tool_time = _current_metrics.total_tool_time
    llm_time = _current_metrics.llm_time
    overhead_time = total_time - agent_time
    
    # Log the main summary using the timing logger
    timing_logger.info(f"🚀 REQUEST COMPLETED [{conci_id}]")
    timing_logger.info(f"📝 Message: {message[:50]}...")
    timing_logger.info(f"⏱️  TIMING BREAKDOWN:")
    timing_logger.info(f"   • Total Request Time: {total_time:.3f}s")
    timing_logger.info(f"   • Agent Processing:   {agent_time:.3f}s")
    timing_logger.info(f"   • LLM Processing:     {llm_time:.3f}s (estimated)")
    timing_logger.info(f"   • Tool Execution:     {total_tool_time:.3f}s")
    timing_logger.info(f"   • Request Overhead:   {overhead_time:.3f}s")
    
    # Log individual tool times
    if _current_metrics.tool_invocations:
        timing_logger.info(f"🔧 TOOL INVOCATIONS:")
        for tool_name, tool_data in _current_metrics.tool_invocations.items():
            if 'start' in tool_data and 'end' in tool_data:
                tool_time = tool_data['end'] - tool_data['start']
                timing_logger.info(f"   • {tool_name}: {tool_time:.3f}s")
    
    # Log percentage breakdown
    if total_time > 0:
        agent_pct = (agent_time / total_time) * 100
        llm_pct = (llm_time / total_time) * 100
        tool_pct = (total_tool_time / total_time) * 100
        overhead_pct = (overhead_time / total_time) * 100
        
        timing_logger.info(f"📊 PERFORMANCE BREAKDOWN:")
        timing_logger.info(f"   • Agent: {agent_pct:.1f}% ({agent_time:.3f}s)")
        timing_logger.info(f"     ├─ LLM: {llm_pct:.1f}% ({llm_time:.3f}s)")
        timing_logger.info(f"     └─ Tools: {tool_pct:.1f}% ({total_tool_time:.3f}s)")
        timing_logger.info(f"   • Overhead: {overhead_pct:.1f}% ({overhead_time:.3f}s)")
    
    timing_logger.info(f"✅ Response: {response[:100]}...")
    timing_logger.info("─" * 80)

def reset_timing():
    """Reset timing metrics"""
    global _current_metrics
    _current_metrics = None 