# The stack uses the name servers of its host

A search opens up to twelve pages at once, and each page needs several name lookups. On a network whose DNS server answered 20 lookups a second and dropped the others, 11 of 16 pages could be read in 43 seconds. With a helper container that asked the same server over TCP, it was 13 pages in 7 seconds. The stack contains no such helper all the same: after the limit of that server was raised, 14 of the 16 pages could be read in 13 seconds without one, and the limit had cost the other devices of the network lookups as well. A helper was rejected because it is one more service to run and hides a fault that belongs to the network.

Governs [Deployment](../specification/deployment/README.md), [Troubleshooting](../specification/deployment/troubleshooting.md), `docker-compose.yml` and `docker-compose.production.yml`.
