# PowerWise studio

Use [the web studio guide](STUDIO.md) to run the FastAPI and PostgreSQL application. With dependencies installed, use `bash studio.sh` and open http://127.0.0.1:8550/. Offline mode is the default.

## Legacy research interfaces and reproduction instructions

# Run the offline PowerWise study
Extract the ZIP, open a terminal in PowerWise-ABM and use Python 3.12. If the supplied packages are already installed, start with the last command.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8505

Open http://127.0.0.1:8505 and click Run resident simulation. ABM.md explains the example and all commands. Installation may require internet for packages. Planning and experiments run on your machine. The released dashboard offers only local policies. No key is needed for the baseline or preview. Read CREWAI.md for optional paid inference.
