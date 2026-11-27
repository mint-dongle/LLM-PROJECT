# req install code
from setuptools import setup, find_packages

with open("req.txt") as f:
    requir = f.read().splitlines()

setup(
    author="Souvik Swayang Prakash",
    email="souviksprakash2004@gmail.com",
    name= "Medical-LLM",
    packages=find_packages(),
    install_requires=requir,
)