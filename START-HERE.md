# Get started with Navigator on Ubuntu or WSL

For a new installation, skip to [Prepare Ubuntu](#prepare-ubuntu). If you already use Navigator, back up your data before upgrading.

## Back up an existing installation

Run these commands from the original project directory while PostgreSQL is running. Adjust the directory if you installed Navigator elsewhere. Use a different backup filename if you already have a file named `before-upgrade.dump`.

```bash
cd ~/projects/navigator
docker compose ps
docker volume ls
mkdir -p backups
umask 077
docker compose exec -T db pg_dump -U navigator -Fc navigator > backups/before-upgrade.dump
docker compose exec -T db pg_restore -l < backups/before-upgrade.dump
sha256sum backups/before-upgrade.dump > backups/before-upgrade.dump.sha256
```

If any command fails, resolve the error before continuing. Store private copies of your source code, `.env`, database dump and checksum outside the project directory. Keep these files out of public repositories.

Keep your existing `.env` and Compose project name. If you set `COMPOSE_PROJECT_NAME` for the original installation, use the same value for the upgrade. The default database volume is `navigator_pgdata`.

**Do not run `docker compose down -v` during an upgrade.** It can delete the volume that holds your PostgreSQL data.

## Prepare Ubuntu

On Windows, enable Ubuntu in Docker Desktop's WSL integration. Alternatively, install Docker Engine and the Compose v2 plugin inside Ubuntu. You only need one Docker engine.

Open an Ubuntu terminal, install the command-line tools and check that Docker is running.

```bash
sudo apt update
sudo apt install -y make openssl unzip
docker version
docker compose version
docker info
free -h
```

If the Docker server does not respond, start Docker Desktop or check the Docker service on Linux. Keep access to the Docker socket restricted.

## Install and sign in

Extract `Navigator.zip` into a new directory. Open the extracted `Navigator` folder containing `compose.yaml`. If you are upgrading, copy your original private `.env` into this folder and verify the Compose project and volume names before starting setup.

Run the following commands from the folder containing `compose.yaml`. The first build needs an internet connection and may take several minutes.

```bash
make setup
docker compose ps
grep '^OPERATOR_KEY=' .env
```

Setup builds the application, starts PostgreSQL and Redis, stops the API and worker, then creates a database backup before starting the upgraded services. If the backup fails, investigate the error before restarting the application.

The last command displays your private operator key. Run it only in a private terminal.

1. Open [Navigator](http://localhost:8070).
2. Enter `local` for the workspace and `operator` for the account.
3. Enter the operator key from `.env` and select **Open workspace**.
4. To enable multi-factor authentication, open **Settings** and select **Set up an authenticator**. Store a private backup of the setup key before adding it to your authenticator app. Enter the six-digit code to confirm enrollment. Navigator has no automated MFA reset.

## Run your first tasks

1. In **Run desk**, choose **Filter stock** and select **Run task**. Select a capture in the execution log to inspect the browser. When the run shows **Done**, download the CSV.
2. In **Workflow builder**, open the Ledger example and select **Save template**. Check the site and every step before selecting **Send for review**. In **Approvals**, reject any plan that does not match your instructions.
3. To use forms or pagination, enable **Allow approved interactions** for the site in **Site rules**. Enter the button or field's accessible name as the target. For the `pages` action, enter a page limit from 1 to 5.

**Keep passwords, one-time codes and private tokens out of workflow steps.** Navigator stores inputs and screenshots in the database.

## Manage memory on a 4 GB WSL installation

Start with the default services. Run training, monitoring and tests one at a time. Use `docker stats --no-stream` to inspect memory usage and `make logs` to investigate errors. Stop the stack with `make down` and restart it with `make up`.

## Restore a backup or roll back an upgrade

Use `make backup` to create a new archive. To restore an older backup, place its dump and matching checksum in the current project's `backups` directory. Replace the filename below if necessary.

```bash
make backup
ls -lt backups
make restore FILE=backups/before-upgrade.dump
```

The restore command creates a separate database and leaves the active database unchanged. Record the new database name and verify the run counts. The restored copy contains only the data present when the backup was taken.

To return to the previous version, stop the upgraded API and worker. Use the saved source and matching `.env`. In the old Compose file, change the database name at the end of `DATABASE_URL` to the restored database name. Rebuild the previous image and check pending requests before restarting the worker to avoid duplicate actions. Keep the original volume intact.

See the [operations and recovery guide](docs/operations.md) for more details.
