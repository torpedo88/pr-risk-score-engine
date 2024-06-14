"""Package setup for pr-risk-score-engine."""

from setuptools import setup, find_packages

setup(
    name="pr-risk-score-engine",
    version="1.0.0",
    description="Automatically assess risk level of pull requests based on changed files.",
    author="Maharjaa",
    packages=find_packages(exclude=["tests"]),
    python_requires=">=3.10",
    install_requires=[
        "click>=8.0",
        "pyyaml>=6.0",
        "requests>=2.28",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "mypy>=1.0",
            "ruff>=0.1",
        ],
    },
    entry_points={
        "console_scripts": [
            "pr-risk=pr_risk_engine.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
    ],
)
