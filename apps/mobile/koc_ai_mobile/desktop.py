"""Keep the desktop preview within its monitor's usable area, including at high DPI."""

import sys


def fitted_bounds(outer, work, gap=8):
    """Return physical x/y/width/height; do not enlarge an already fitting window."""
    left, top, right, bottom = outer
    work_left, work_top, work_right, work_bottom = work
    work_width, work_height = work_right - work_left, work_bottom - work_top
    if min(work_width, work_height, right - left, bottom - top) <= 0:
        raise ValueError("Window and monitor bounds must have positive dimensions.")
    pad_x = min(max(0, gap), (work_width - 1) // 2)
    pad_y = min(max(0, gap), (work_height - 1) // 2)
    width = min(right - left, work_width - 2 * pad_x)
    height = min(bottom - top, work_height - 2 * pad_y)
    x = max(work_left + pad_x, min(left, work_right - pad_x - width))
    y = max(work_top + pad_y, min(top, work_bottom - pad_y - height))
    return x, y, width, height


def fit_window_to_work_area(window):
    if sys.platform != "win32" or window.fullscreen:
        return False
    # Use native physical pixels for both the window and monitor. Kivy's logical
    # size and screen pixels differ at 125%/150%; mixing them hides the footer.
    import ctypes
    from ctypes import wintypes

    class MonitorInfo(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("monitor", wintypes.RECT),
            ("work", wintypes.RECT),
            ("flags", wintypes.DWORD),
        ]

    try:
        api = ctypes.WinDLL("user32", use_last_error=True)
        api.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        api.GetWindowRect.restype = wintypes.BOOL
        api.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        api.GetClientRect.restype = wintypes.BOOL
        api.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        api.MonitorFromWindow.restype = wintypes.HANDLE
        api.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
        api.GetMonitorInfoW.restype = wintypes.BOOL
        api.IsZoomed.argtypes = [wintypes.HWND]
        api.IsIconic.argtypes = [wintypes.HWND]
        api.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        api.SetWindowPos.restype = wintypes.BOOL
        context_fn = getattr(api, "SetThreadDpiAwarenessContext", None)
        if context_fn:
            context_fn.argtypes = [ctypes.c_void_p]
            context_fn.restype = ctypes.c_void_p
        hwnd = window.get_window_info().window
        if not hwnd or api.IsZoomed(hwnd) or api.IsIconic(hwnd):
            return False
        previous = context_fn(ctypes.c_void_p(-4)) if context_fn else None
        try:
            outer, client = wintypes.RECT(), wintypes.RECT()
            monitor = MonitorInfo()
            monitor.size = ctypes.sizeof(monitor)
            if not (
                api.GetWindowRect(hwnd, ctypes.byref(outer))
                and api.GetClientRect(hwnd, ctypes.byref(client))
                and api.GetMonitorInfoW(
                    api.MonitorFromWindow(hwnd, 2), ctypes.byref(monitor)
                )
            ):
                return False
            old = (outer.left, outer.top, outer.right, outer.bottom)
            area = monitor.work
            target = fitted_bounds(old, (area.left, area.top, area.right, area.bottom))
            if target == (
                outer.left,
                outer.top,
                outer.right - outer.left,
                outer.bottom - outer.top,
            ):
                return False
            frame_w = outer.right - outer.left - client.right
            frame_h = outer.bottom - outer.top - client.bottom
            size = window.system_size
            scale_x, scale_y = (
                client.right / max(1, size[0]),
                client.bottom / max(1, size[1]),
            )
            window.minimum_width = min(
                window.minimum_width,
                max(1, int((target[2] - frame_w) / max(0.01, scale_x))),
            )
            window.minimum_height = min(
                window.minimum_height,
                max(1, int((target[3] - frame_h) / max(0.01, scale_y))),
            )
            # SWP_NOZORDER | SWP_NOACTIVATE: preserve focus and leave hidden QA
            # windows hidden; only position/size changes and SDL relays the resize.
            return bool(api.SetWindowPos(hwnd, None, *target, 0x0014))
        finally:
            if context_fn and previous:
                context_fn(previous)
    except (AttributeError, OSError, TypeError):
        # Other window providers and unavailable native APIs retain normal sizing.
        return False
