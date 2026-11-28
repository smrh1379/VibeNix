{
  lib,
  python312Packages,
  fetchPypi,
}:

python312Packages.buildPythonPackage rec {
  pname = "kserve-storage";
  version = "0.16.0";

  src = fetchPypi {
    pname = "kserve_storage";
    inherit version;
    hash = "sha256-xgLnWegsPF18RLxwxt0dfnrZwsX7AK3b8AdT594Bac4=";
  };

  pyproject = true;
  build-system = [ python312Packages.setuptools ];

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
    pyyaml
  ];

  pythonImportsCheck = [ "kserve_storage" ];
}
