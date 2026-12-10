# Moving a bind-mounted database into a named volume

Detail for the Known pitfalls in `SKILL.md`. Prove the copy before anything points at it.

Happy path:

1. Stop every writer (indexers, schedulers, anything that writes the data folder).
2. Copy from a read-only mount of the old folder into the new volume.
3. Compare both sides before anything points at the volume: the row count per collection, the integrity check, and a checksum of every file.
4. Start only the database server. Confirm each container mounts its exact volume name, and compare the count the server itself reports before starting the indexers.
5. Keep the old folder until the new one has been checked and backed up.

Run the script detached, with a trap that rolls back on a signal: a closed terminal or a tool timeout can cut it halfway.

Before deleting or moving the old folder, confirm with `docker inspect` of every running container that none still mounts it (see the stale-handle bullet in `SKILL.md`).
