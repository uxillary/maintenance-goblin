"""Bounded, real-time metric history and inexpensive Tk sparkline rendering."""
from collections import deque
import math
import tkinter as tk


class MetricHistory:
    """Keep actual timestamps, including gaps, for at most one minute."""
    def __init__(self, seconds=60):
        self.seconds = seconds
        self.samples = deque(maxlen=64)

    def add(self, timestamp, value):
        if value is not None and (not math.isfinite(value) or not 0 <= value <= 100):
            value = None
        self.samples.append((timestamp, value))
        while self.samples and self.samples[0][0] < timestamp - self.seconds:
            self.samples.popleft()


class Sparkline(tk.Canvas):
    def __init__(self, parent, history, **kwargs):
        super().__init__(parent, height=26, highlightthickness=0, borderwidth=0, **kwargs)
        self.history = history
        self.stroke = "#8dc76a"
        self.muted = "#aab8c8"
        self.bind("<Configure>", lambda _event: self.redraw())

    def redraw(self):
        self.delete("all")
        width, height = max(1, self.winfo_width()), max(1, self.winfo_height())
        self.create_line(0, height-1, width, height-1, fill=self.muted, dash=(1,4))
        if not self.history.samples:
            return
        now = self.history.samples[-1][0]
        points = []
        def flush():
            if len(points) >= 4:
                self.create_line(*points, fill=self.stroke, width=2)
            elif points:
                x, y = points
                self.create_oval(x-2, y-2, x+2, y+2, fill=self.stroke, outline="")
            points.clear()
        for timestamp, value in self.history.samples:
            if value is None:
                flush()
                continue
            points.extend((max(2, (1-(now-timestamp)/60)*(width-4)),
                           2+(1-value/100)*(height-5)))
        flush()


def attention_required(result):
    return result.attention or result.status in {"failed", "indeterminate"}


def session_state(results, stopped=False):
    if any(attention_required(result) for result in results):
        return "attention"
    return "stopped" if stopped else "finished"
