from setuptools import setup

# Kept alongside pyproject.toml so `pip install -e .` also works with the old pip/setuptools on Ubuntu 22.04.
setup(name="rescue_core", version="0.1.0", packages=["rescue_core"],
      install_requires=["numpy<2", "mujoco==3.9.0", "pillow", "matplotlib"])
