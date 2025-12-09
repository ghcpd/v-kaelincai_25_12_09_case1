#!/bin/bash
# Setup script for Greenfield Appointment Booking System

echo "Setting up Greenfield Appointment Booking System..."

# Install dependencies
pip install -r requirements.txt

# Create necessary directories
mkdir -p logs results

# Set environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"

echo "Setup complete. Run ./run_tests.sh to execute tests."