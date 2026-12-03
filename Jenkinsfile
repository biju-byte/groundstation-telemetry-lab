// Alternative to the GitHub Actions workflow, for teams running Jenkins.
// Requires the Docker Pipeline plugin and an agent with Docker available.
pipeline {
  agent none
  options { timestamps() }

  stages {
    stage('Lint & test') {
      agent { docker { image 'python:3.12-slim'; args '-e HOME=/tmp' } }
      steps {
        sh 'python -m pip install --user -r requirements-dev.txt'
        sh 'python -m ruff check .'
        sh 'python -m pytest'
      }
    }

    stage('Build image') {
      agent any
      steps {
        sh "docker build -t telemetry-sim:${env.BUILD_NUMBER} ."
      }
    }
  }
}
