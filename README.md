# RetainCart
Private workspace for the RetainCart internship project and deployment setup.

Live review site: https://retain-cart.onrender.com/

Deployed on Render with a Free Docker web service and Free PostgreSQL in Singapore. The preview database expires on **December 21, 2026**. Test-account passwords are private runtime secrets and are not stored in this repository.


## Deployment source

This private repository contains the reviewed Retain Cart project implementation for deployment. Original team source: https://github.com/Team-B-Infosys-springboard/team-b-milestone1, commit `759e73f3badc3fdb1ce82bce72e967ded4d81627`. Team contributors retain credit for their respective code, data pipeline and model work. The repository remains private.

The root Dockerfile serves the React frontend and FastAPI prediction backend together. `render.yaml` targets this repository's `main` branch. See `LOCAL_DEMO.md` for the application workflow. Persistent hosting requires PostgreSQL and private bootstrap-account environment values; no credentials or local databases are included.
