# Disk full on a node

Alert: `NodeDiskUsageHigh` above 90 percent for 10 minutes.

1. Find the largest directories: `du -xh / --max-depth=2 | sort -h | tail -20`.
2. Container logs are the usual cause. Check `/var/log/pods`.
3. Remove unused images: `crictl rmi --prune`.
4. If usage is still above 90 percent, cordon the node and open a ticket to resize the disk.
