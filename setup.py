from setuptools import setup, find_packages

setup(
    name="scanthis",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[],
    entry_points={
        "console_scripts": [
            "scanthis=scanthis.cli:main",
        ],
    },
    python_requires=">=3.7",
)
