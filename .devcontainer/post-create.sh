#!/bin/bash

set -euo pipefail

pipx install uv
dotnet tool update -g docfx
sudo apt-get autoclean
sudo apt-get clean
