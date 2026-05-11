from setuptools import setup, find_packages

setup(
    name="ogp_common",
    version="1.0.0",
    packages=find_packages(),
    install_requires=[
        "fastapi>=0.109.0",
        "sqlalchemy>=2.0.0",
        "psycopg2-binary>=2.9.0",
        "redis>=5.0.0",
        "confluent-kafka>=2.3.0",
        "pyjwt>=2.8.0",
        "pydantic>=2.5.0",
        "pydantic-settings>=2.1.0",
    ],
    python_requires=">=3.11",
)
