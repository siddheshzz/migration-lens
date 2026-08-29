"""
Connectors sub-package.

Each connector reads a data source and returns a normalized ``polars.DataFrame``.
The engine never knows what format the data came from — connector isolation is absolute.

Registering a new connector requires only a new file in this directory and an
entry in :class:`ConnectorFactory`.
"""
