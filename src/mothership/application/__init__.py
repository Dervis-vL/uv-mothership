"""Application layer: the use cases, and the ports they need from the outside world.

Use cases orchestrate the domain and talk to the outside world only through ports, so
they can be tested with in-memory fakes. This layer imports only from the domain.
"""
