# Not used in the comparison

`nobackup_2_20261213T235039Z` stopped during its preload (499,979 of 500,000 swipes accepted): the laptop's disk filled
up at 15:52 PST (2026-12-13), Docker's virtual machine got write errors and stopped. Causes: the restore checks left
each restored copy behind in an unnamed Docker volume (2.9 GB; fixed with `docker rm -v` in pg_restore_verify.sh),
PostgreSQL's write-ahead log (2.9 GB under the EC2 tuning), my local Tomcat's access log (587 MB) and the raw JMeter
files, on a disk that had little free space to begin with.
The two runs before it had finished (15:50) and passed; the comparison uses them and two new runs taken afterwards.
