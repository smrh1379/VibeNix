{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

let
  googleCloudStorageV2_14 = (python3Packages."google-cloud-storage").overrideAttrs (oldAttrs: {
    pname = "google-cloud-storage";
    version = "2.14.0";
    sha256 = lib.fakeHash;
    src = python3Packages.fetchPypi {
      pname = "google-cloud-storage";
      version = "2.14.0";
      sha256 = "sha256-LSP89ZtV57RTNnKcFIuxxGRGjGnV77ruMPcgHdkOuX4=";
    };
  });
in
python3Packages.buildPythonApplication rec {
  pname = "kserve-storage";
  version = "0.16.0";

  src = python3Packages.fetchPypi {
    pname = "kserve_storage";
    version = version;
    sha256 = "sha256-xgLnWegsPF18RLxwxt0dfnrZwsX7AK3b8AdT594Bac4=";
  };

  pyproject = true;
  build-system = with python3Packages; [ setuptools ];

  propagatedBuildInputs = [
    python3Packages.requests
    googleCloudStorageV2_14
    python3Packages."azure-storage-blob"
    python3Packages."azure-storage-file-share"
    python3Packages."azure-identity"
    python3Packages.boto3
    python3Packages."huggingface-hub"
  ];

  pythonImportsCheck = [
    "requests"
    "google.cloud.storage"
    "azure.storage.blob"
    "azure.identity"
    "boto3"
    "huggingface_hub"
  ];

  # Optional: test dependencies
  # nativeCheckInputs = with python3Packages; [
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
