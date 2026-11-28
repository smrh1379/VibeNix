{
  lib,
  python312Packages,
  fetchFromGitHub,
}:

python312Packages.buildPythonPackage rec {
  pname = "kserve-storage";
  version = "0.16.0";

  src = python312Packages.fetchPypi {
    pname = "kserve_storage";
    inherit version;
    hash = "sha256-xgLnWegsPF18RLxwxt0dfnrZwsX7AK3b8AdT594Bac4=";
  };

  pyproject = true;
  build-system = [ python312Packages.setuptools ];

  # Nixpkgs provides google-cloud-storage 3.x.
  pythonRelaxDeps = [ "google-cloud-storage" ];

  dependencies = with python312Packages; [
    requests
    google-cloud-storage
    azure-storage-blob
    azure-storage-file-share
    azure-identity
    boto3
    huggingface-hub
    hf-transfer
  ];

  pythonImportsCheck = [ "kserve_storage" ];

  # Optional: test dependencies
  # nativeCheckInputs = with python312Packages; [
  #   pytestCheckHook
  # ];

  # Optional: disable tests if they don't work in sandbox
  # doCheck = false;

  # Optional: specific tests to run
  # pytestFlagsArray = [
  #   "tests/"
  #   "-k 'not test_network'"
  # ];
}
