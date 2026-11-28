{
  lib,
  python3Packages,
  fetchPypi,
}:

python3Packages.buildPythonApplication rec {
  pname = "kserve-storage";
  version = "0.16.0";

  pyproject = true;

  src = fetchPypi {
    pname = "kserve_storage";
    inherit version;
    hash = "sha256-xgLnWegsPF18RLxwxt0dfnrZwsX7AK3b8AdT594Bac4=";
  };

  build-system = with python3Packages; [
    setuptools
  ];

  dependencies = with python3Packages; [
    requests
    (google-cloud-storage.overridePythonAttrs (oldAttrs: rec {
      version = "2.19.0";
      src = fetchPypi {
        pname = "google_cloud_storage";
        inherit version;
        hash = "sha256-zQXp5xkbpstok02Ot2BU2b5FYqqJ28Qjb+7k19UTQrI=";
      };
    }))
    azure-storage-blob
    azure-storage-file-share
    azure-identity
    boto3
    huggingface-hub
  ];

  pythonImportsCheck = [
    "kserve_storage"
  ];
}
