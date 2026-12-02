from setuptools import setup

package_name = "rescue_sim"
setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", ["launch/rescue.launch.py"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Aeromodelling Club IIT BHU",
    maintainer_email="aeromodelling@example.com",
    description="MuJoCo drone rescue simulation nodes",
    license="MIT",
    entry_points={
        "console_scripts": [
            "sim_node = rescue_sim.sim_node:main",
            "controller_node = rescue_sim.controller_node:main",
            "tuner = rescue_sim.tuner:main",
        ],
    },
)
