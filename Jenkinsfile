pipeline {
    agent any

    options {
        buildDiscarder(logRotator(numToKeepStr: '10', artifactNumToKeepStr: '10'))
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
    }

    triggers {
        // Poll GitHub once per minute. A production Jenkins can use a GitHub
        // webhook instead when Jenkins has a reachable public HTTPS address.
        pollSCM('H/1 * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                bat 'git log -1 --oneline'
            }
        }

        stage('Prepare Python Environment') {
            steps {
                bat '''
                if not exist .venv\\Scripts\\python.exe python -m venv .venv
                .venv\\Scripts\\python.exe -m pip install --disable-pip-version-check -r requirements.txt
                .venv\\Scripts\\python.exe --version
                '''
            }
        }

        stage('Compile Check') {
            steps {
                bat '.venv\\Scripts\\python.exe -m compileall -q app.py booking tests'
            }
        }

        stage('Automated Tests') {
            steps {
                bat '''
                if not exist build\\test-results mkdir build\\test-results
                .venv\\Scripts\\python.exe -m pytest tests\\test_service.py tests\\test_routes.py ^
                  --junitxml=build\\test-results\\junit.xml ^
                  --cov=booking --cov=app ^
                  --cov-report=term-missing ^
                  --cov-report=xml:build\\test-results\\coverage.xml ^
                  --cov-report=html:build\\test-results\\coverage-html
                '''
            }
        }

        stage('Package Release') {
            steps {
                bat '''
                if not exist build mkdir build
                .venv\\Scripts\\python.exe -m zipfile -c build\\golf-booking-%BUILD_NUMBER%.zip app.py booking static templates requirements.txt README.md
                '''
            }
        }

        stage('Deploy and Health Check') {
            steps {
                powershell '''
                .\\scripts\\deploy_local.ps1 -Port 5050
                '''
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'build/test-results/junit.xml'
            archiveArtifacts artifacts: 'build/*.zip,build/test-results/coverage.xml,build/test-results/coverage-html/**', fingerprint: true
        }
        success {
            echo 'CI/CD completed: tests passed, release archived, and health check succeeded.'
        }
        failure {
            echo 'CI/CD failed. Inspect the failing stage and Jenkins console log.'
        }
    }
}

