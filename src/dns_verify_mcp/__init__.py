"""dns-verify-mcp: passive DNS verification MCP server.

Exposes a ``resolve_mx`` tool (and an optional ``resolve_mx_batch``) used as a
pre-send "bounce gate" for cold-email outreach. The server reads public DNS
records (MX, A/AAAA, TXT) only. It does NOT send mail, open SMTP connections,
probe hosts, or call any third-party verification API.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
